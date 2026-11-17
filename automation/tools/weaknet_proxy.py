# -*- coding: utf-8 -*-
"""青商城弱网注入代理（PC 侧限速，经 adb reverse 供真机使用）。
用法: python weaknet_proxy.py [port]
档位由同目录 weaknet_profile.json 控制（每条新连接读取，可热切换）:
  {"bps_down": 62500, "bps_up": 62500, "latency_ms": 100}
仅做 CONNECT 隧道限速（HTTPS 不解密），不改证书、不碰资金通道。
"""
import asyncio, json, os, sys, time

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8888
HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE = os.path.join(HERE, 'weaknet_profile.json')
LOG = os.path.join(HERE, 'weaknet_proxy.log')


def prof():
    try:
        with open(PROFILE, encoding='utf-8') as f:
            p = json.load(f)
        return float(p.get('bps_down', 62500)), float(p.get('bps_up', 62500)), float(p.get('latency_ms', 100))
    except Exception:
        return 62500.0, 62500.0, 100.0


def log(msg):
    line = time.strftime('%H:%M:%S ') + msg
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')
    print(line, flush=True)


class Bucket:
    """令牌桶限速：rate 字节/秒，容量=1秒量，避免突发超档。"""
    def __init__(self, rate):
        self.rate = max(rate, 1.0)
        self.tokens = self.rate
        self.t = time.monotonic()

    async def consume(self, n):
        while True:
            now = time.monotonic()
            self.tokens = min(self.rate, self.tokens + (now - self.t) * self.rate)
            self.t = now
            if self.tokens >= n:
                self.tokens -= n
                return
            await asyncio.sleep((n - self.tokens) / self.rate)


async def relay(reader, writer, bucket):
    try:
        while True:
            data = await reader.read(16384)
            if not data:
                break
            await bucket.consume(len(data))
            writer.write(data)
            await writer.drain()
    except Exception:
        pass
    finally:
        try:
            writer.close()
        except Exception:
            pass


async def handle(client_r, client_w):
    peer = client_w.get_extra_info('peername')
    try:
        head = await asyncio.wait_for(client_r.readuntil(b'\r\n\r\n'), timeout=15)
    except Exception:
        client_w.close()
        return
    line = head.split(b'\r\n')[0].decode('latin1')
    parts = line.split()
    if len(parts) >= 2 and parts[0].upper() == 'CONNECT':
        hostport = parts[1]
        host, _, port = hostport.rpartition(':')
        port = int(port or 443)
        down, up, lat = prof()
        log('CONNECT %s profile down=%.0fB/s up=%.0fB/s lat=%.0fms' % (hostport, down, up, lat))
        try:
            await asyncio.sleep(lat / 1000.0)
            srv_r, srv_w = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=20)
        except Exception as e:
            log('CONNECT fail %s %s' % (hostport, e))
            client_w.write(b'HTTP/1.1 502 Bad Gateway\r\n\r\n')
            await client_w.drain()
            client_w.close()
            return
        client_w.write(b'HTTP/1.1 200 Connection established\r\n\r\n')
        await client_w.drain()
        await asyncio.gather(relay(client_r, srv_w, Bucket(up)), relay(srv_r, client_w, Bucket(down)))
    else:
        # 明文 HTTP 直接拒绝（被测 App 全 HTTPS），避免误用
        log('NON-CONNECT rejected: %s' % line)
        client_w.write(b'HTTP/1.1 405 Only CONNECT supported\r\n\r\n')
        await client_w.drain()
        client_w.close()


async def main():
    server = await asyncio.start_server(handle, '127.0.0.1', PORT)
    log('weaknet proxy listening 127.0.0.1:%d' % PORT)
    async with server:
        await server.serve_forever()


if __name__ == '__main__':
    asyncio.run(main())
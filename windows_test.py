import argparse, asyncio, csv, datetime, json, math, os, secrets, socket, struct, time, urllib.request, threading
from pathlib import Path
SERVICE='9e410000-abcd-4567-8123-123456789abc'
CTL=SERVICE.replace('0000-','0001-',1)
DATA=SERVICE.replace('0000-','0002-',1)
RESULT=SERVICE.replace('0000-','0003-',1)

def metrics(sent, received, size, duration):
    return dict(packets_sent=sent, packets_received=received, bytes_received=size,
                duration_s=duration, packet_loss_pct=round(100*(sent-received)/sent,4) if sent else None,
                throughput_mbps=round(size*8/duration/1e6,6) if duration>0 else None)

def wifi(args, wifi_ready, ble_ready):
    token=secrets.randbits(64); sent=0; row={'rssi_source':'MacBook CoreWLAN (LOQ hotspot)'}
    url=f'http://{args.ip}:8765'
    def request(path, data=None):
        with urllib.request.urlopen(url+path, data=data, timeout=5) as resp: return json.load(resp)
    try:
        request('/start',str(token).encode())
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.connect((args.ip,8766)); s.settimeout(2)
            echo=b'ECHO'+secrets.token_bytes(12); start=time.perf_counter(); s.send(echo)
            try:
                if s.recv(64)==echo: row['rtt_ms']=round((time.perf_counter()-start)*1000,3)
            except OSError: pass
            wifi_ready.set(); ble_ready.wait(45)
            start=time.monotonic(); remaining=args.wifi_bytes
            while remaining and time.monotonic()-start<args.timeout:
                size=min(1000,remaining); s.send(struct.pack('!QI',token,sent)+bytes(size)); sent+=1; remaining-=size
                if sent%10==0: time.sleep(.001)
        time.sleep(1)
        result=request('/result')
        if result['token']!=token: raise RuntimeError('Session mismatch')
        row.update(metrics(sent,result['received'],result['bytes'],result['duration'])); row['rssi_dbm']=result['rssi']
        row['status']='success' if result['bytes']==args.wifi_bytes else ('no_data' if not result['received'] else 'partial')
    except Exception as exc: row.update(status='measurement_error',error=str(exc),packets_sent=sent)
    finally: wifi_ready.set()
    return row

async def ble(args, wifi_ready, ble_ready):
    row={'rssi_source':'LOQ BLE scan (MacBook advertising; reverse direction)'}; sent=0
    try:
        from bleak import BleakClient, BleakScanner
        devices=await BleakScanner.discover(timeout=5,return_adv=True)
        matches=[(d,a) for d,a in devices.values() if SERVICE in [u.lower() for u in a.service_uuids] or a.local_name=='WirelessLab']
        if args.ble_address: matches=[(d,a) for d,a in devices.values() if d.address.lower()==args.ble_address.lower()]
        if len(matches)!=1: raise RuntimeError(f'Expected one BLE receiver; found {len(matches)}')
        dev, adv=matches[0]; row['rssi_dbm']=adv.rssi
        token=secrets.randbits(32)
        async with BleakClient(dev,timeout=12) as client:
            start=time.perf_counter(); await client.write_gatt_char(CTL,struct.pack('!BI',1,token),response=True)
            row['rtt_ms']=round((time.perf_counter()-start)*1000,3)
            char=client.services.get_characteristic(DATA); limit=min(char.max_write_without_response_size, 244)-8
            if limit<1: raise RuntimeError('BLE MTU too small')
            remaining=args.ble_bytes; ble_ready.set(); await asyncio.to_thread(wifi_ready.wait, 45); start=time.monotonic()
            while remaining and time.monotonic()-start<args.timeout:
                size=min(limit,remaining)
                await asyncio.wait_for(client.write_gatt_char(char,struct.pack('!II',token,sent)+bytes(size),response=False),timeout=5)
                sent+=1; remaining-=size
                await asyncio.sleep(args.ble_interval)
            await asyncio.sleep(1)
            result=await asyncio.wait_for(client.read_gatt_char(RESULT),timeout=5)
            t,n,b,ms=struct.unpack('!IIII',result)
            if t!=token: raise RuntimeError('Session mismatch')
            row.update(metrics(sent,n,b,ms/1000)); row['status']='success' if b==args.ble_bytes else ('no_data' if not n else 'partial')
    except Exception as exc: row.update(status='measurement_error',error=str(exc),packets_sent=sent)
    finally: ble_ready.set()
    return row

async def run(args):
    wifi_ready, ble_ready = threading.Event(), threading.Event()
    return await asyncio.gather(asyncio.to_thread(wifi,args,wifi_ready,ble_ready),ble(args,wifi_ready,ble_ready))

FIELDS=['rssi_dbm','rssi_source','throughput_mbps','packet_loss_pct','rtt_ms','packets_sent','packets_received','bytes_received','duration_s','status','error']
def save(args,distance,results):
    row={'timestamp':datetime.datetime.now().astimezone().isoformat(),'distance_m':distance,'wifi_target_bytes':args.wifi_bytes,'ble_target_bytes':args.ble_bytes}
    for prefix,result in zip(('wifi','ble'),results):
        for k in FIELDS: row[f'{prefix}_{k}']=result.get(k)
    path=Path(args.output); exists=path.exists() and path.stat().st_size>0
    with path.open('a',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=row.keys())
        if not exists: writer.writeheader()
        writer.writerow(row); f.flush(); os.fsync(f.fileno())
    print(json.dumps(row,indent=2))

def main():
    p=argparse.ArgumentParser(); p.add_argument('--ip',required=True); p.add_argument('--ble-address'); p.add_argument('--wifi-bytes',type=int,default=10_000_000); p.add_argument('--ble-bytes',type=int,default=10_000_000); p.add_argument('--timeout',type=float,default=1800); p.add_argument('--ble-interval',type=float,default=.005); p.add_argument('--output',default='results.csv'); args=p.parse_args()
    if min(args.wifi_bytes,args.ble_bytes,args.timeout)<=0 or args.ble_interval<0: p.error('Invalid settings')
    used=set(); path=Path(args.output)
    if path.exists() and path.stat().st_size:
        with path.open(encoding='utf-8-sig',newline='') as f: used={int(r['distance_m']) for r in csv.DictReader(f)}
    while True:
        d=input('Jarak meter (q untuk selesai): ').strip()
        if d.lower()=='q': break
        if not d.isdigit() or int(d)<1 or int(d) in used: print('Masukkan jarak bulat baru'); continue
        distance=int(d); print('Mengukur dua link; tunggu...'); results=asyncio.run(run(args)); save(args,distance,results); used.add(distance)
        if all(r['status'] in ('measurement_error','no_data') for r in results): print('Kedua link gagal/bermasalah. Periksa alasan sebelum menyimpulkan batas jangkauan.')
if __name__=='__main__': main()

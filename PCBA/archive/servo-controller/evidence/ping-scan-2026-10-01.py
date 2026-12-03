import serial, time, sys
port="/dev/cu.usbmodem5C842888141"
def pkt(i,inst,params=b""):
    b=bytes([i,len(params)+2,inst])+params
    return b"\xff\xff"+b+bytes([(~sum(b))&0xff])
found=[]
for baud in (1000000,500000,115200,57600):
    s=serial.Serial(port,baud,timeout=0.03)
    s.reset_input_buffer()
    # broadcast ping
    s.write(pkt(0xFE,1)); time.sleep(0.1); r=s.read(256)
    print(f"{baud} broadcast -> {r.hex() or '-'}")
    for i in range(0,31):
        s.reset_input_buffer(); s.write(pkt(i,1)); r=s.read(32)
        if r and r!=pkt(i,1):
            print(f"{baud} id {i} -> {r.hex()}"); found.append((baud,i,r.hex()))
        elif r: print(f"{baud} id {i} echo only")
    s.close()
print("FOUND",found)

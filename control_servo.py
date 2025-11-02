import sys, time, re
import pygame as pg
import serial, serial.tools.list_ports as lp

BAUD = 115200

def list_candidate_ports():
    c=[]
    for p in lp.comports():
        d=f"{p.device} {p.manufacturer or ''} {p.description or ''}".lower()
        if any(k in d for k in ["arduino","wchusb","ch340","usb serial","silabs","cp210"]): c.append(p.device)
    if sys.platform.startswith("win"):
        for n in range(3,11): c.append(f"COM{n}")
    else:
        c+=["/dev/ttyACM0","/dev/ttyUSB0"]
    r=[]
    for x in c:
        if x not in r: r.append(x)
    return r

def try_connect(port):
    try:
        s=serial.Serial(port,BAUD,timeout=0.2)
        time.sleep(2.0)
        t0=time.time()
        while time.time()-t0<0.5:
            if s.in_waiting: _=s.readline()
            else: time.sleep(0.05)
        return s
    except Exception:
        return None

def send_angles(ser, angles):
    if ser is None: return False,"NO PORT"
    try:
        line=" ".join(str(max(0,min(180,int(a)))) for a in angles)+"\n"
        ser.write(line.encode("utf-8")); ser.flush()
        ack=""
        t0=time.time()
        while time.time()-t0<0.1 and ser.in_waiting:
            ack=ser.readline().decode("utf-8","ignore").strip()
        return True, ack or "OK?"
    except Exception as e:
        return False, str(e)

pg.init()
W,H=720,520
screen=pg.display.set_mode((W,H))
pg.display.set_caption("PCA9685 Servo Panel — Text Inputs")
clock=pg.time.Clock()
FONT=pg.font.SysFont(None,24)
BIG =pg.font.SysFont(None,28)

NUM=9
values=["90"]*NUM
focused=0
status="Not connected"
status_ok=False

class TextBox:
    def __init__(self, rect, text="90"):
        self.rect=pg.Rect(rect)
        self.text=text
        self.focus=False
        self.caret=len(text)
        self.blink=0
    def handle_event(self, ev):
        if ev.type==pg.MOUSEBUTTONDOWN and ev.button==1:
            self.focus=self.rect.collidepoint(ev.pos)
            if self.focus:
                self.caret=len(self.text)
            return self.focus
        if self.focus and ev.type==pg.KEYDOWN:
            if ev.key==pg.K_BACKSPACE:
                if self.caret>0:
                    self.text=self.text[:self.caret-1]+self.text[self.caret:]; self.caret-=1
            elif ev.key==pg.K_DELETE:
                if self.caret<len(self.text):
                    self.text=self.text[:self.caret]+self.text[self.caret+1:]
            elif ev.key==pg.K_LEFT:
                self.caret=max(0,self.caret-1)
            elif ev.key==pg.K_RIGHT:
                self.caret=min(len(self.text),self.caret+1)
            elif ev.key==pg.K_HOME:
                self.caret=0
            elif ev.key==pg.K_END:
                self.caret=len(self.text)
            elif ev.key in (pg.K_RETURN, pg.K_KP_ENTER):
                return "enter"
            elif ev.unicode and ev.unicode.isprintable():
                if re.fullmatch(r"[0-9]", ev.unicode):
                    self.text=self.text[:self.caret]+ev.unicode+self.text[self.caret:]; self.caret+=1
        return None
    def valid(self):
        if not self.text: return False
        try:
            v=int(self.text)
            return 0<=v<=180
        except: return False
    def value(self):
        try: return max(0,min(180,int(self.text)))
        except: return 90
    def draw(self,surf,label):
        bg=(40,40,45)
        if self.focus: bg=(55,55,60)
        if self.text and not self.valid(): bg=(80,40,40)
        pg.draw.rect(surf,bg,self.rect,border_radius=8)
        pg.draw.rect(surf,(120,120,130),self.rect,2,border_radius=8)
        t=FONT.render(self.text or "",True,(230,230,230))
        surf.blit(t,(self.rect.x+10,self.rect.y+8))
        lab=FONT.render(label,True,(255,255,150))
        surf.blit(lab,(self.rect.x,self.rect.y-22))
        if self.focus:
            self.blink=(self.blink+1)%60
            if self.blink<30:
                cx=FONT.size((self.text or "")[:self.caret])[0]
                pg.draw.line(surf,(230,230,230),(self.rect.x+10+cx,self.rect.y+6),(self.rect.x+10+cx,self.rect.y+self.rect.h-6),2)

boxes=[]
cols,rows=3,3
cell_w=W//cols
cell_h=(H-160)//rows
bw,bh=150,38
sx=(cell_w-bw)//2
sy=(cell_h-bh)//2+80
for i in range(NUM):
    c=i%cols; r=i//cols
    x=c*cell_w+sx; y=r*cell_h+sy
    boxes.append(TextBox((x,y,bw,bh),"90"))

def draw_button(rect,text,enabled=True):
    r=pg.Rect(rect)
    bg=(60,90,60) if enabled else (60,60,60)
    pg.draw.rect(screen,bg,r,border_radius=10)
    pg.draw.rect(screen,(140,180,140) if enabled else (100,100,100),r,2,border_radius=10)
    screen.blit(BIG.render(text,True,(240,240,240)),(r.x+14,r.y+8))
    return r

def all_valid():
    return all(b.valid() for b in boxes)

port_list=list_candidate_ports()
port_idx=0
ser=None

def autoconnect():
    global ser,status,status_ok,port_idx
    for i,p in enumerate(port_list):
        s=try_connect(p)
        if s:
            ser=s; port_idx=i
            status,f""
            status="Connected: "+p
            status_ok=True
            return
    status="No ports found. Press Shift+C to cycle/connect."
    status_ok=False

autoconnect()

running=True
while running:
    dt=clock.tick(60)
    for ev in pg.event.get():
        if ev.type==pg.QUIT: running=False
        elif ev.type==pg.KEYDOWN:
            if ev.key==pg.K_ESCAPE: running=False
            if (pg.key.get_mods() & pg.KMOD_SHIFT) and ev.key==pg.K_c:
                if not port_list: port_list=list_candidate_ports()
                if port_list:
                    port_idx=(port_idx+1)%len(port_list)
                    s=try_connect(port_list[port_idx])
                    if s:
                        ser=s; status=f"Connected: {port_list[port_idx]}"; status_ok=True
                    else:
                        status=f"Failed: {port_list[port_idx]}"; status_ok=False
                else:
                    status="No ports discovered"; status_ok=False
        if ev.type in (pg.MOUSEBUTTONDOWN, pg.KEYDOWN):
            for i,b in enumerate(boxes):
                res=b.handle_event(ev)
                if res=="enter":
                    if all_valid():
                        vals=[b.value() for b in boxes]
                        ok,ack=send_angles(ser,vals)
                        status=(f"Sent: {vals}" if ok else f"Send failed: {ack}")
                        status_ok=ok

    screen.fill((20,20,25))
    screen.blit(BIG.render("PCA9685 Servo Control — Text Inputs",True,(220,220,255)),(24,20))
    screen.blit(FONT.render("Type angles (0–180) in each box. Press Enter in a box or click Send.",True,(200,200,210)),(24,52))
    screen.blit(FONT.render("Shift+C: cycle/connect ports | Reset sets all to 90°",True,(200,200,210)),(24,76))

    for i,b in enumerate(boxes):
        b.draw(screen,f"S{i+1}")

    send_rect=draw_button((W-310,H-90,120,44),"Send",all_valid())
    reset_rect=draw_button((W-170,H-90,120,44),"Reset",True)

    for ev in pg.event.get(pg.MOUSEBUTTONDOWN):
        if ev.button==1:
            if send_rect.collidepoint(ev.pos):
                if all_valid():
                    vals=[b.value() for b in boxes]
                    ok,ack=send_angles(ser,vals)
                    status=(f"Sent: {vals}" if ok else f"Send failed: {ack}")
                    status_ok=ok
                else:
                    status="Invalid value(s). Use 0–180."; status_ok=False
            elif reset_rect.collidepoint(ev.pos):
                for b in boxes: b.text="90"; b.caret=len(b.text)
                status="Reset to 90°"; status_ok=True

    bar=pg.Rect(0,H-34,W,34)
    pg.draw.rect(screen,(35,35,40),bar)
    color=(150,240,170) if status_ok else (255,180,160)
    screen.blit(FONT.render(status,True,color),(16,H-26))
    port_str=(ser.port if ser else "None")
    screen.blit(FONT.render(f"Port: {port_str}",True,(200,200,200)),(W-220,H-26))

    pg.display.flip()

try:
    if ser: ser.close()
except: pass
pg.quit()

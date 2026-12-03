"""Native Windows desktop GUI for the Ant Esports MK1300 V2."""
import os, sys, math, colorsys, json, queue, random, time, threading, tkinter as tk
from collections import Counter
from tkinter import ttk, colorchooser, messagebox, simpledialog, filedialog
try:
    import ctypes
except ImportError:
    ctypes = None

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from mk1300.driver import HIDDriver
from mk1300.layout import KEYBOARD_LAYOUT, KEY_COUNT
from mk1300.categories import ALL_PATTERNS, CATEGORIES, get_category
from mk1300.brand_effects import BRAND_LOGOS
from mk1300.config import load_settings, save_settings, CONFIG_DIR
from mk1300.rgb_mapping import MAX_LED_INDEX, load_default_direct_profile
from mk1300.keycodes import ALL_ACTIONS, ACTION_BY_TUPLE, describe_key_tuple, get_default_mappings

BG = '#10131d'; PANEL = '#191e2b'; PANEL2 = '#222a3b'; FG = '#e7eaf3'; MUTED = '#9aa6bd'; ACCENT = '#8b7cff'; GREEN = '#52d6a5'

# On-board firmware effect mode names (match the Linux GUI / CLI).
HW_MODE_NAMES = ['Light Off', 'Static', 'Breath', 'Swing', 'Spin', 'Stream', 'Bloom', 'UDWawe', 'Cross', 'Rain', 'Meteor', 'TrigSpread', 'TrigSpread Reverse', 'TrigSingle', 'Soduko', 'Tide', 'UserLight']

# Brand-inspired quick colours for the painter.
BRAND_SWATCHES = [('Razer', '#44d62c'), ('Corsair', '#ffd400'), ('Logitech', '#00b8fc'), ('HyperX', '#e02222'), ('SteelSeries', '#ff5200'), ('Ducky', '#ff69b4'), ('Keychron', '#e8a33d'), ('Alienware', '#00f0ff')]

_key_counts=Counter(k.name for k in KEYBOARD_LAYOUT)
_key_seen=Counter()
LAYOUT_KEY_IDS=[]
for _key in KEYBOARD_LAYOUT:
    _key_seen[_key.name]+=1
    if _key_counts[_key.name]>1:
        _side='Left' if _key_seen[_key.name]==1 else 'Right'
        LAYOUT_KEY_IDS.append(f'{_key.name} {_side}')
    else:
        LAYOUT_KEY_IDS.append(_key.name)

# Software animation library: (name, description).
ANIMATED_EFFECTS = [
    ('Rainbow Wave', 'The classic diagonal rainbow sweeping across the whole board.'),
    ('Chroma Wave', 'Two rainbow waves roll outward from the centre (Razer Chroma style).'),
    ('Spectrum Cycle', 'The whole board rotates smoothly through the full spectrum (Razer Spectrum).'),
    ('Double Ripple', 'Twin ripples pulse outward from both sides (Razer Double Ripple).'),
    ('Fireworks', 'Random colourful bursts explode and fade across the keys (Razer Fireworks).'),
    ('Starlight', 'Random keys twinkle on and off like falling stars (Razer Starlight).'),
    ('Typing Reactive', 'Keys you press light up and fade away as you type (Razer Reactive).'),
    ('Color Shift', 'The entire board slowly drifts through one colour (Corsair Color Shift).'),
    ('Color Pulse', 'One colour breathes in and out across the board (Corsair Color Pulse).'),
    ('Visor', 'A scanning bar sweeps across the board with a glowing tail (Corsair Visor).'),
    ('Rain Drop', 'Drops of light fall down the columns (Logitech G Rain).'),
    ('Aurora Flow', 'Northern-light curtains flowing over the keys.'),
    ('Lava Lamp', 'Warm molten blobs slowly drifting under the keys.'),
    ('Snake Chase', 'A glowing snake with a rainbow tail chases around the board.'),
    ('Tornado', 'A spiral of light spins around the centre of the board.'),
    ('Audio Meter', 'Simulated equalizer columns bouncing like a music visualiser.'),
    ('Inferno', 'Embers flicker in deep reds and oranges.'),
    ('Ocean Flow', 'Cool ocean waves roll across the rows.'),
    ('Neon Breathing', 'Neon purple keys breathe in and out.'),
    ('Matrix Rain', 'Green code rain, hacker style.'),
    ('Ripple', 'Circular ripples expanding from the centre.'),
]

# Virtual-key codes for the Typing Reactive effect (Windows).
_VK_MAP = {c: ord(c) for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'}
_VK_MAP.update({'Esc': 0x1B, '-': 0xBD, '=': 0xBB, '\u2190': 0x08, 'Tab': 0x09, '[': 0xDB, ']': 0xDD, '\\': 0xDC, 'Caps': 0x14, ';': 0xBA, "'": 0xDE, 'Enter': 0x0D, '<': 0xBC, '>': 0xBE, '?': 0xBF, 'Shift': 0x10, 'Ctrl': 0x11, 'Win': 0x5B, 'Alt': 0x12, 'Space': 0x20, 'Menu': 0x5D, 'Fn': None})

class MK1300App:
    def __init__(self, root):
        self.root = root; self.root.title('MK1300 V2 Control Center'); self.root.geometry('1120x790'); self.root.minsize(920,680); self.root.configure(bg=BG)
        self.driver = HIDDriver(on_log=self.log); self.connected = False
        self.anim_stop_event = threading.Event(); self.animation_thread = None; self.animation_active = False
        self.anim_brightness_value = 85; self.anim_speed_value = 5
        self.software_lighting_active=False
        self.software_color_brightness=1.0
        self.last_caps_state=None
        self.active_macro_triggers=set()
        self.layer_mappings={0:get_default_mappings(0),1:get_default_mappings(1)}
        self.software_macros=[]
        self.settings = load_settings(); self.selected = 0; self.colors = [(0,0,0) for _ in KEYBOARD_LAYOUT]; self.paint = '#8b7cff'; self.user_light_mode = int(self.settings.get('user_light_mode', 16))
        self.patterns = ALL_PATTERNS; self.filtered = list(self.patterns)
        self.anim_state = {}
        self.anim_colors = []      # preview buffer for the running animation
        self.fade_thread = None    # fade-out worker after Stop
        self._ui_queue = queue.Queue()
        self.root.after(50, self._drain_ui_queue)
        # Per-key virtual-key codes for the Typing Reactive effect.
        self.key_vk = [_VK_MAP.get(k.name) for k in KEYBOARD_LAYOUT]
        self._style(); self._build(); self._draw_keyboard(); self._refresh_patterns()
        self.root.after(50,self._poll_caps_lock)
        self.root.protocol('WM_DELETE_WINDOW', self.close)

    def post(self, fn):
        """Run a UI update on the main thread, safely from any worker thread."""
        if threading.current_thread() is threading.main_thread():
            try: fn()
            except tk.TclError: pass
        else:
            self._ui_queue.put(fn)

    def _drain_ui_queue(self):
        try:
            while True:
                fn = self._ui_queue.get_nowait()
                try: fn()
                except tk.TclError: pass
        except queue.Empty:
            pass
        try: self.root.after(50, self._drain_ui_queue)
        except tk.TclError: pass

    def _style(self):
        s=ttk.Style(); s.theme_use('clam')
        s.configure('.', background=BG, foreground=FG, fieldbackground=PANEL, bordercolor=PANEL2, font=('Segoe UI',10))
        s.configure('TFrame', background=BG); s.configure('Panel.TFrame', background=PANEL)
        s.configure('TLabel', background=BG, foreground=FG); s.configure('Muted.TLabel', background=BG, foreground=MUTED)
        s.configure('Title.TLabel', background=BG, foreground=FG, font=('Segoe UI Semibold',21))
        s.configure('TButton', background=PANEL2, foreground=FG, padding=(12,8), borderwidth=0)
        s.map('TButton', background=[('active',ACCENT),('disabled','#303646')])
        s.configure('Accent.TButton', background=ACCENT, foreground='white')
        s.configure('TNotebook', background=BG, borderwidth=0); s.configure('TNotebook.Tab', background=PANEL, foreground=MUTED, padding=(18,10)); s.map('TNotebook.Tab', background=[('selected',PANEL2)], foreground=[('selected',FG)])
        s.configure('TCombobox', fieldbackground=PANEL2, background=PANEL2, foreground=FG, arrowcolor=FG)
        s.configure('Horizontal.TScale', background=BG, troughcolor=PANEL2)
        s.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=26); s.map('Treeview',background=[('selected',ACCENT)])

    def _build(self):
        top=ttk.Frame(self.root,padding=(22,16)); top.pack(fill='x')
        ttk.Label(top,text='MK1300 V2',style='Title.TLabel').pack(side='left')
        ttk.Label(top,text='  WINDOWS CONTROL CENTER',style='Muted.TLabel').pack(side='left',pady=(8,0))
        self.status=ttk.Label(top,text='●  Not connected',style='Muted.TLabel'); self.status.pack(side='right',padx=10)
        self.connect_btn=ttk.Button(top,text='Connect keyboard',style='Accent.TButton',command=self.connect); self.connect_btn.pack(side='right')
        self.tabs=ttk.Notebook(self.root); self.tabs.pack(fill='both',expand=True,padx=18,pady=(0,14))
        self.tab_patterns=ttk.Frame(self.tabs); self.tab_animated=ttk.Frame(self.tabs); self.tab_painter=ttk.Frame(self.tabs); self.tab_hardware=ttk.Frame(self.tabs); self.tab_mapping=ttk.Frame(self.tabs); self.tab_key_functions=ttk.Frame(self.tabs)
        self.tabs.add(self.tab_patterns,text='  Lighting patterns  '); self.tabs.add(self.tab_animated,text='  Animated effects  '); self.tabs.add(self.tab_painter,text='  Custom painter  '); self.tabs.add(self.tab_hardware,text='  Hardware effects  '); self.tabs.add(self.tab_mapping,text='  RGB mapping recovery  '); self.tabs.add(self.tab_key_functions,text='  Profiles, Fn & macros  ')
        self._build_patterns(); self._build_animated(); self._build_painter(); self._build_hardware(); self._build_rgb_mapping(); self._build_key_functions()
        logbox=ttk.Frame(self.root,padding=(18,0,18,12)); logbox.pack(fill='x')
        ttk.Label(logbox,text='DEVICE LOG',style='Muted.TLabel').pack(anchor='w')
        self.log_text=tk.Text(logbox,height=4,bg='#0b0e15',fg='#aebbd2',insertbackground=FG,relief='flat',font=('Consolas',9),state='disabled'); self.log_text.pack(fill='x',pady=(5,0))

    def _build_patterns(self):
        wrap=ttk.Frame(self.tab_patterns,padding=16); wrap.pack(fill='both',expand=True)
        left=ttk.Frame(wrap); left.pack(side='left',fill='y',padx=(0,16))
        ttk.Label(left,text='Find a lighting pattern').pack(anchor='w')
        self.search=tk.StringVar(); ent=ttk.Entry(left,textvariable=self.search,width=31); ent.pack(fill='x',pady=(6,10)); self.search.trace_add('write',lambda *_:self._refresh_patterns())
        self.cat=tk.StringVar(value='all'); cats=['all']+[c.id for c in CATEGORIES if c.id!='all']
        ttk.Combobox(left,textvariable=self.cat,values=cats,state='readonly',width=28).pack(fill='x',pady=(0,8)); self.cat.trace_add('write',lambda *_:self._refresh_patterns())
        self.pattern_count=ttk.Label(left,text='',style='Muted.TLabel'); self.pattern_count.pack(anchor='w',pady=(0,6))
        self.pattern_list=tk.Listbox(left,width=36,height=24,bg=PANEL,fg=FG,selectbackground=ACCENT,selectforeground='white',relief='flat',highlightthickness=0,font=('Segoe UI',10)); self.pattern_list.pack(fill='both',expand=True); self.pattern_list.bind('<<ListboxSelect>>',self._choose_pattern)
        right=ttk.Frame(wrap); right.pack(side='left',fill='both',expand=True)
        ttk.Label(right,text='LIVE KEYBOARD PREVIEW',style='Muted.TLabel').pack(anchor='w')
        self.preview=tk.Canvas(right,height=270,bg=BG,highlightthickness=0); self.preview.pack(fill='x',pady=8)
        row=ttk.Frame(right); row.pack(fill='x',pady=5)
        ttk.Label(row,text='Brightness').pack(side='left'); self.brightness=tk.IntVar(value=int(self.settings.get('brightness',100))); ttk.Scale(row,from_=5,to=100,variable=self.brightness,orient='horizontal').pack(side='left',fill='x',expand=True,padx=12); self.bright_label=ttk.Label(row,text='100%'); self.bright_label.pack(side='right'); self.brightness.trace_add('write',lambda *_:self.bright_label.configure(text=f'{self.brightness.get():.0f}%'))
        self.pattern_name=ttk.Label(right,text='Choose a pattern',style='Title.TLabel'); self.pattern_name.pack(anchor='w',pady=(12,4))
        ttk.Label(right,text='Select a pattern, then apply it to your keyboard.',style='Muted.TLabel').pack(anchor='w')
        actions=ttk.Frame(right); actions.pack(anchor='w',pady=18)
        ttk.Button(actions,text='Apply pattern',style='Accent.TButton',command=self.apply_pattern).pack(side='left')
        ttk.Button(actions,text='Apply brightness',command=self.apply_pattern_brightness).pack(side='left',padx=8)
        ttk.Button(actions,text='💡 Lights off',command=self.lights_off).pack(side='left')

    def _build_animated(self):
        f=ttk.Frame(self.tab_animated,padding=20); f.pack(fill='both',expand=True)
        ttk.Label(f,text='SOFTWARE ANIMATIONS',style='Title.TLabel').pack(anchor='w')
        ttk.Label(f,text=f'{len(ANIMATED_EFFECTS)} live software animations sent frame-by-frame through the loaded RGB mapping. Keep this app open while they run; Caps Lock stays white and keys without a confirmed binding stay dark. On-board effects use the keyboard firmware mapping.',style='Muted.TLabel',wraplength=900,justify='left').pack(anchor='w',pady=(4,10))
        self.anim_preview=tk.Canvas(f,height=225,bg=BG,highlightthickness=0); self.anim_preview.pack(fill='x',pady=(0,10))
        controls=ttk.Frame(f); controls.pack(fill='x')
        ttk.Label(controls,text='Effect').grid(row=0,column=0,sticky='w',padx=(0,12),pady=8)
        self.anim_effect=tk.StringVar(value=ANIMATED_EFFECTS[0][0])
        ttk.Combobox(controls,textvariable=self.anim_effect,state='readonly',width=24,values=[n for n,_ in ANIMATED_EFFECTS]).grid(row=0,column=1,sticky='w')
        self.anim_effect.trace_add('write',lambda *_:self._update_anim_desc())
        ttk.Label(controls,text='Direction').grid(row=0,column=2,sticky='w',padx=(28,10))
        self.anim_direction=tk.StringVar(value='Left to right')
        ttk.Combobox(controls,textvariable=self.anim_direction,state='readonly',width=17,values=['Left to right','Right to left']).grid(row=0,column=3,sticky='w')
        ttk.Label(controls,text='Speed').grid(row=1,column=0,sticky='w',pady=8)
        self.anim_speed=tk.IntVar(value=5); ttk.Scale(controls,from_=1,to=10,variable=self.anim_speed,orient='horizontal',length=220).grid(row=1,column=1,sticky='w')
        self.anim_speed_label=ttk.Label(controls,text='5 / 10'); self.anim_speed_label.grid(row=1,column=2,sticky='w',padx=(8,0))
        self.anim_speed.trace_add('write',lambda *_:self._update_anim_speed())
        ttk.Label(controls,text='Brightness').grid(row=1,column=3,sticky='w',padx=(18,8))
        self.anim_brightness=tk.IntVar(value=85); ttk.Scale(controls,from_=0,to=100,variable=self.anim_brightness,orient='horizontal',length=220).grid(row=1,column=4,sticky='w')
        self.anim_bright_label=ttk.Label(controls,text='85%'); self.anim_bright_label.grid(row=1,column=5,sticky='w',padx=(8,0))
        self.anim_brightness.trace_add('write',lambda *_:self._update_anim_brightness())
        self.anim_desc=ttk.Label(f,text='',style='Muted.TLabel',wraplength=780,justify='left'); self.anim_desc.pack(anchor='w',pady=(10,0)); self._update_anim_desc()
        actions=ttk.Frame(f); actions.pack(anchor='w',pady=14)
        self.anim_start_btn=ttk.Button(actions,text='▶  Start animation',style='Accent.TButton',command=self.start_animation); self.anim_start_btn.pack(side='left')
        self.anim_stop_btn=ttk.Button(actions,text='■  Stop',command=self.stop_animation,state='disabled'); self.anim_stop_btn.pack(side='left',padx=8)
        self.anim_status=ttk.Label(actions,text='●  Stopped',style='Muted.TLabel'); self.anim_status.pack(side='left',padx=14)
        ttk.Label(f,text='Tip: animations are software-driven, not stored in keyboard firmware. Stopping one fades the board to black.\nTyping Reactive lights up the real keys you press — works while the animation runs, even in games.',style='Muted.TLabel').pack(anchor='w')

    def _update_anim_desc(self):
        name=self.anim_effect.get()
        desc=next((d for n,d in ANIMATED_EFFECTS if n==name), '')
        self.anim_desc.configure(text=f'💡  {desc}')

    def _update_anim_speed(self):
        self.anim_speed_value=max(1,min(10,int(float(self.anim_speed.get()))))
        self.anim_speed_label.configure(text=f'{self.anim_speed_value} / 10')

    def _update_anim_brightness(self):
        self.anim_brightness_value=max(0,min(100,int(float(self.anim_brightness.get()))))
        self.anim_bright_label.configure(text=f'{self.anim_brightness_value}%')

    @staticmethod
    def _hsv_rgb(h, s=1.0, v=1.0):
        return tuple(int(round(c*255)) for c in colorsys.hsv_to_rgb((h%360)/360.0,max(0,min(1,s)),max(0,min(1,v))))

    def _poll_pressed(self):
        """Return layout indices of keys currently held down (Windows only)."""
        if ctypes is None or sys.platform!='win32': return []
        try:
            get_state=ctypes.windll.user32.GetAsyncKeyState
            return [i for i,vk in enumerate(self.key_vk) if vk is not None and get_state(vk)&0x8000]
        except Exception:
            return []

    def _advance_state(self, effect, state, step=1.0):
        """Once-per-frame bookkeeping for the stateful effects."""
        rnd=state.setdefault('rand',random.Random())
        if effect=='Fireworks':
            bursts=state.setdefault('fw',[])
            spawn_chance=1.0-(1.0-0.30)**max(0.0,step)
            if len(bursts)<6 and rnd.random()<spawn_chance:
                bursts.append({'x':rnd.uniform(1.5,12.0),'y':rnd.uniform(0.5,3.5),'hue':rnd.uniform(0,360),'age':0.0,'life':rnd.uniform(2.2,3.4)})
            for b in bursts: b['age']+=0.16*step
            state['fw']=[b for b in bursts if b['age']<b['life']]
        elif effect=='Starlight':
            stars=state.setdefault('stars',{}); hues=state.setdefault('star_hue',{})
            for i in list(stars):
                stars[i]-=0.10*step
                if stars[i]<=0.0: stars.pop(i); hues.pop(i,None)
            n=1 if rnd.random()<min(1.0,0.55*step) else (2 if rnd.random()<min(1.0,0.25*step) else 0)
            free=[k.index for k in KEYBOARD_LAYOUT if k.index not in stars]
            if free and len(stars)<14:
                for i in rnd.sample(free,min(n,len(free))):
                    stars[i]=1.0; hues[i]=rnd.uniform(0,360)
        elif effect=='Typing Reactive':
            typed=state.setdefault('typed',{})
            for i in list(typed):
                hue,life=typed[i]; life-=0.10*step
                if life<=0.0: typed.pop(i)
                else: typed[i]=(hue,life)
            for i in self._poll_pressed(): typed[i]=(rnd.uniform(0,360),1.0)
        elif effect=='Rain Drop':
            drops=state.setdefault('rain',[])
            for d in drops: d['pos']+=0.55*step
            state['rain']=[d for d in drops if d['pos']<5.6]
            spawn_chance=1.0-(1.0-0.35)**max(0.0,step)
            if len(state['rain'])<10 and rnd.random()<spawn_chance:
                cols=sorted(set(k.x+k.w/2.0 for k in KEYBOARD_LAYOUT))
                state['rain'].append({'col':rnd.choice(cols),'pos':-0.5})

    def _animation_frame(self, effect, phase, brightness, direction, state):
        out=[]; sign=1 if direction=='Left to right' else -1
        for k in KEYBOARD_LAYOUT:
            x=(k.x+k.w/2)/15.0; y=k.y/4.0
            if effect=='Rainbow Wave':
                hue=(x*300*sign+phase*105-y*18)%360; rgb=self._hsv_rgb(hue,0.95,1.0)
            elif effect=='Chroma Wave':
                radius=abs(x-0.45)
                bell=max(0.0,math.cos((radius*0.55-phase*1.6*sign)*math.pi))**2
                hue=(x*30+phase*120*sign)%360
                rgb=self._hsv_rgb(hue,0.95,0.15+0.85*bell)
            elif effect=='Spectrum Cycle':
                rgb=self._hsv_rgb((phase*140+y*12)%360,1.0,1.0)
            elif effect=='Double Ripple':
                best=0.0; best_hue=200
                for cx,cy,off in ((0.17,0.5,0.0),(0.82,0.5,math.pi)):
                    dx=(x-cx)*1.7; dy=(y-cy)*1.0; d=math.sqrt(dx*dx+dy*dy)
                    ring=0.5+0.5*math.cos((d*7.0-phase*2.8*sign+off)*math.pi)
                    val=ring*math.exp(-d*1.1)
                    if val>best: best=val; best_hue=(190+ring*95+phase*40)%360
                rgb=self._hsv_rgb(best_hue,0.9,0.05+best*0.95)
            elif effect=='Fireworks':
                val=0.0; hue=45
                for b in state.get('fw',[]):
                    dx=(x-b['x'])*1.4; dy=(y-b['y'])*1.1; d=math.sqrt(dx*dx+dy*dy)
                    glow=math.exp(-((d-b['age']*2.6)**2)*2.2)*(1.0-b['age']/b['life'])
                    if glow>val: val=glow; hue=b['hue']
                rgb=self._hsv_rgb(hue,0.9,min(1.0,val*1.4))
            elif effect=='Starlight':
                life=state.get('stars',{}).get(k.index,0.0)
                rgb=self._hsv_rgb(state.get('star_hue',{}).get(k.index,45),0.7,math.sin(life*math.pi)*1.1) if life>0 else (0,0,0)
            elif effect=='Typing Reactive':
                lit=state.get('typed',{}).get(k.index)
                rgb=self._hsv_rgb(lit[0],0.85,min(1.0,lit[1]*1.2)) if lit else (0,0,0)
            elif effect=='Color Shift':
                rgb=self._hsv_rgb((phase*35)%360,1.0,0.95)
            elif effect=='Color Pulse':
                pulse=0.08+0.92*(0.5+0.5*math.sin(phase*2.6))
                rgb=self._hsv_rgb(285,0.95,pulse)
            elif effect=='Visor':
                # Sweep in the layout's real 15-unit coordinate space and
                # travel beyond both edges so the tail fades before wrapping.
                width=max(key.x+key.w for key in KEYBOARD_LAYOUT)
                tail_len=2.5
                travel=width+2*tail_len
                sweep=(phase*6.0)%travel
                pos=(-tail_len+sweep) if sign>0 else (width+tail_len-sweep)
                d=abs((k.x+k.w/2.0)-pos)
                tail=math.exp(-d*d*0.55)
                rgb=self._hsv_rgb((200+x*8)%360,0.9,0.04+tail*0.96)
            elif effect=='Rain Drop':
                val=0.0; colc=k.x+k.w/2.0
                for dr in state.get('rain',[]):
                    if abs(dr['col']-colc)>0.6: continue
                    d=dr['pos']-y*4.0
                    if abs(d)<0.3: val=1.0
                    elif 0.3<=d<=2.0: val=max(val,1.0-(d-0.3)/1.7)
                rgb=self._hsv_rgb(197,0.85,max(0.04,val))
            elif effect=='Aurora Flow':
                v1=math.sin(x*1.2+phase*1.1); v2=math.sin(x*0.5-phase*0.7+y*1.4)
                hue=(150+v1*45+v2*70)%360
                val=0.12+0.88*(0.5+0.5*math.sin(x*2.4-phase*1.8+y*1.2))
                rgb=self._hsv_rgb(hue,0.9,val)
            elif effect=='Lava Lamp':
                v=math.sin(x*1.3+phase*0.7)+math.sin(y*1.8-phase*0.5)+math.sin((x+y)*0.8+phase*0.35)
                n=(v/3+1)/2
                rgb=self._hsv_rgb(6+n*32,1.0,0.08+n*n*0.92)
            elif effect=='Snake Chase':
                W,H=13.0,4.0; per=2*(W+H)
                def point(s):
                    s%=1.0; d=s*per
                    if d<W: return (d,0.0)
                    d-=W
                    if d<H: return (W,d)
                    d-=H
                    if d<W: return (W-d,H)
                    d-=W
                    return (0.0,H-d)
                val=0.0; hue=0
                for t in range(18):
                    px,py=point(phase*0.25*sign+t*0.010)
                    dist=math.hypot((k.x+k.w/2.0)-px,k.y-py)
                    v=math.exp(-((dist*2.2)**2))*(1.0-t/18.0)
                    if v>val: val=v; hue=(phase*120+t*10)%360
                rgb=self._hsv_rgb(hue,0.95,max(0.02,val))
            elif effect=='Tornado':
                ang=math.atan2((y-0.5)*1.0,(x-0.45)*0.5)*180/math.pi
                diff=(ang+phase*160*sign)%360
                if diff>180: diff-=360
                bell=math.exp(-((diff/38.0)**2))
                rgb=self._hsv_rgb((phase*70+y*20)%360,0.9,0.06+0.94*bell)
            elif effect=='Audio Meter':
                col=int(round(k.x+k.w/2))%14
                level=abs(0.6*math.sin(phase*2.3+col*1.7)+0.4*math.sin(phase*3.7+col*0.9))
                level=min(1.0,level); bar=level*5.0
                if k.y+1.0>=bar:
                    rgb=self._hsv_rgb(110-level*110,0.95,0.15+0.85*(1.0-abs(k.y+0.5-bar)/5.0))
                else:
                    rgb=self._hsv_rgb(110,0.95,0.02)
            elif effect=='Inferno':
                flicker=0.62+0.30*(0.5+0.5*math.sin(phase*4.7+k.index*2.13))+0.08*(0.5+0.5*math.sin(phase*11.3+k.index*0.71))
                hue= max(0,42-y*25-flicker*9); rgb=self._hsv_rgb(hue,1.0,min(1,flicker+0.12))
            elif effect=='Ocean Flow':
                wave=0.5+0.5*math.sin((x*8*sign-y*2.5-phase*1.8)*math.pi)
                rgb=self._hsv_rgb(185+wave*28,0.88,0.22+wave*0.78)
            elif effect=='Neon Breathing':
                pulse=0.18+0.82*(0.5+0.5*math.sin(phase*2.2))
                hue=(285+(k.index%7)*7+(x*28))%360
                rgb=self._hsv_rgb(hue,0.82,pulse)
            elif effect=='Matrix Rain':
                col=round(x*14); head=(phase*2.0*sign+col*0.73)%6.0
                dist=(y*5-head)%6.0
                intensity=max(0.04,1.0-dist/3.0) if dist<3 else 0.035
                if dist<0.55: intensity=1.0
                rgb=self._hsv_rgb(112,0.95,intensity)
            else:  # Ripple
                dx=(x-0.5)*1.7; dy=(y-0.5)*1.0; radius=math.sqrt(dx*dx+dy*dy)
                ring=0.5+0.5*math.cos((radius*7.0-phase*2.8*sign)*math.pi)
                envelope=0.22+0.78*math.exp(-radius*1.1)
                rgb=self._hsv_rgb(190+ring*95,0.9,0.08+ring*envelope*0.92)
            out.append(tuple(int(c*brightness) for c in rgb))
        return out

    def start_animation(self):
        if not self.connected:
            messagebox.showwarning('Not connected','Connect your MK1300 V2 first.'); return
        if not any(row.get('verified') for row in self.led_map_rows):
            messagebox.showwarning('No RGB mapping','Import or record a verified LED-to-physical-key profile in RGB mapping recovery first.'); return
        serial=self.driver.device_info.get('serial_number','')
        if self.rgb_profile_serial and serial and self.rgb_profile_serial!=serial:
            messagebox.showerror('Serial mismatch','This RGB mapping profile belongs to a different keyboard serial number.'); return
        effect=self.anim_effect.get(); direction=self.anim_direction.get()
        mapped={row.get('physical_key') for row in self.led_map_rows if row.get('verified')}
        complete_mapping=(len(mapped)==len(LAYOUT_KEY_IDS) and mapped==set(LAYOUT_KEY_IDS))
        unmapped=[key_id for key_id in LAYOUT_KEY_IDS if key_id not in mapped]
        self.log(f'Starting {effect} through {len(mapped)} physical-key RGB bindings.')
        if unmapped:
            self.log('Software animation uses the loaded RGB bindings; unmapped keys will stay dark: '+', '.join(unmapped))
        self.software_lighting_active=True
        if self.animation_thread and self.animation_thread.is_alive():
            self.anim_stop_event.set()
            self.animation_thread.join()
        self.anim_stop_event=threading.Event(); stop=self.anim_stop_event
        self.anim_state={'typed':{},'stars':{},'star_hue':{},'fw':[],'rain':[]}
        self.anim_start_btn.configure(state='disabled'); self.anim_stop_btn.configure(state='normal')
        self.anim_status.configure(text='●  Starting…',foreground=ACCENT)
        def worker():
            try:
                self.driver.set_oem_light_effect_mode(self.user_light_mode)
                self.animation_active=True
                self.post(lambda:self.anim_status.configure(text=f'●  Running: {effect}',foreground=GREEN))
                phase=0.0; frame_no=0; previous_frame=time.perf_counter(); last_led_colors={}
                speed=max(1,min(10,int(self.anim_speed_value)))
                old_period=max(0.12,0.78-(speed-1)*0.065)
                phase_rate=(0.16+speed*0.035)/old_period
                target_period=max(0.05,0.16-(speed-1)*0.012)
                while not stop.is_set() and self.connected:
                    frame_started=time.perf_counter()
                    elapsed=max(0.001,frame_started-previous_frame)
                    previous_frame=frame_started
                    self._advance_state(effect,self.anim_state,elapsed/old_period)
                    brightness=self.anim_brightness_value/100.0
                    colors=self._animation_frame(effect,phase,brightness,direction,self.anim_state)
                    frame_updates=self._make_rgb_updates(colors,1.0)
                    if complete_mapping:
                        # The known chunked matrix protocol updates the entire
                        # frame in seven HID reports instead of one per key.
                        # Only use it with a complete map so no physical key is
                        # inadvertently blacked out by an unmapped slot.
                        self.driver.set_all_key_colors_fast(self._make_rgb_buffer(colors,1.0),MAX_LED_INDEX+1)
                    else:
                        updates=[item for item in frame_updates if last_led_colors.get(item[0])!=item[1:]]
                        last_led_colors={item[0]:item[1:] for item in frame_updates}
                        self.driver.set_key_colors_fast(updates)
                    if frame_no%2==0:
                        self.post(lambda c=colors:self._show_animation_preview(c))
                    phase+=phase_rate*elapsed
                    frame_no+=1
                    remaining=target_period-(time.perf_counter()-frame_started)
                    if remaining>0 and stop.wait(remaining): break
            except Exception as e:
                self.log('Animation error: '+str(e))
                self.post(lambda err=str(e):messagebox.showerror('Animation failed',err))
            finally:
                self.animation_active=False
                self.post(self._animation_stopped_ui)
        self.animation_thread=threading.Thread(target=worker,daemon=True); self.animation_thread.start()

    def _show_animation_preview(self, colors):
        self.anim_colors=colors
        if hasattr(self,'anim_preview'):
            preview=list(colors)
            if self._caps_lock_on() and 'Caps' in LAYOUT_KEY_IDS: preview[LAYOUT_KEY_IDS.index('Caps')]=(255,255,255)
            self._draw_to(self.anim_preview,preview)

    def _animation_stopped_ui(self):
        self.anim_start_btn.configure(state='normal'); self.anim_stop_btn.configure(state='disabled')
        self.anim_status.configure(text='●  Stopped',foreground=MUTED)

    def _stop_anims_blocking(self):
        """Fully stop the animation AND its fade-out before any device write."""
        if self.animation_thread and self.animation_thread.is_alive():
            self.anim_stop_event.set()
            if self.animation_thread is not threading.current_thread(): self.animation_thread.join()
        if self.fade_thread and self.fade_thread.is_alive() and self.fade_thread is not threading.current_thread():
            self.fade_thread.join()

    def stop_animation(self):
        if self.animation_thread and self.animation_thread.is_alive():
            self.anim_stop_event.set(); self.anim_status.configure(text='●  Fading out…',foreground=MUTED)
            self.fade_thread=threading.Thread(target=self._fade_after_stop,daemon=True); self.fade_thread.start()
        else:
            self._animation_stopped_ui()

    def _fade_after_stop(self):
        """Smoothly fade the board to black after an animation stops."""
        try:
            if self.animation_thread and self.animation_thread.is_alive(): self.animation_thread.join()
            if self.connected:
                base=self.anim_colors if self.anim_colors else self.colors
                for step in range(7,0,-1):
                    f=step/7.0
                    rgb=self._make_rgb_buffer([tuple(int(c*f) for c in col) for col in base],1.0)
                    try: self.driver.set_key_colors_fast(self._make_rgb_updates([tuple(int(c*f) for c in col) for col in base],1.0))
                    except Exception: break
                    time.sleep(0.06)
        except Exception: pass
        self.post(self._animation_stopped_ui)

    def _build_painter(self):
        f=ttk.Frame(self.tab_painter,padding=18); f.pack(fill='both',expand=True)
        ttk.Label(f,text='CUSTOM KEY PAINTER',style='Title.TLabel').pack(anchor='w')
        ttk.Label(f,text='Choose a colour, select keys on the keyboard, and send your design.',style='Muted.TLabel').pack(anchor='w',pady=(3,12))
        self.paint_canvas=tk.Canvas(f,height=300,bg=BG,highlightthickness=0); self.paint_canvas.pack(fill='x'); self.paint_canvas.bind('<Button-1>',self._paint_click)
        row=ttk.Frame(f); row.pack(fill='x',pady=10)
        self.paint_swatch=tk.Label(row,text='  Selected colour  ',bg=self.paint,fg='white',padx=14,pady=8); self.paint_swatch.pack(side='left')
        ttk.Button(row,text='Choose colour',command=self.choose_paint).pack(side='left',padx=8)
        ttk.Button(row,text='Fill all keys',command=self.fill_all).pack(side='left')
        ttk.Button(row,text='Clear',command=self.clear_colors).pack(side='left',padx=8)
        ttk.Label(row,text='Brightness').pack(side='left',padx=(18,4))
        self.paint_brightness=tk.IntVar(value=int(self.settings.get('paint_brightness',100)))
        ttk.Scale(row,from_=0,to=100,variable=self.paint_brightness,orient='horizontal',length=150).pack(side='left',padx=6)
        self.paint_bright_label=ttk.Label(row,text='100%'); self.paint_bright_label.pack(side='left')
        self.paint_brightness.trace_add('write',lambda *_:self.paint_bright_label.configure(text=f'{self.paint_brightness.get():.0f}%'))
        ttk.Button(row,text='Apply colours',style='Accent.TButton',command=self.apply_custom).pack(side='right')
        ttk.Button(row,text='Apply brightness',command=self.apply_custom).pack(side='right',padx=8)
        self.selected_label=ttk.Label(f,text='No key selected',style='Muted.TLabel'); self.selected_label.pack(anchor='w')
        sw=ttk.Frame(f); sw.pack(fill='x',pady=(8,0))
        ttk.Label(sw,text='Brand logos').pack(side='left',padx=(0,8))
        for name,hexc in BRAND_SWATCHES:
            tk.Button(sw,text=name,bg=hexc,fg='#0b0e15',relief='flat',font=('Segoe UI',8,'bold'),padx=6,command=lambda h=hexc,n=name:self._apply_brand_logo(n,h)).pack(side='left',padx=2)
        tk.Button(sw,text='💡 Lights off',bg='#2b3040',fg=FG,relief='flat',font=('Segoe UI',8,'bold'),padx=6,command=self.lights_off).pack(side='left',padx=(10,2))
        prow=ttk.Frame(f); prow.pack(fill='x',pady=(8,0))
        ttk.Label(prow,text='Presets').pack(side='left',padx=(0,8))
        self.preset_var=tk.StringVar()
        self.preset_combo=ttk.Combobox(prow,textvariable=self.preset_var,values=list(self._read_presets().keys()),state='readonly',width=20); self.preset_combo.pack(side='left')
        ttk.Button(prow,text='Load',command=self.load_preset).pack(side='left',padx=(6,2))
        ttk.Button(prow,text='Save current…',command=self.save_preset).pack(side='left',padx=2)
        ttk.Button(prow,text='Delete',command=self.delete_preset).pack(side='left',padx=2)
        ttk.Button(prow,text='🎲 Random',command=self.random_colors).pack(side='left',padx=2)

    def _build_hardware(self):
        f=ttk.Frame(self.tab_hardware,padding=22); f.pack(fill='both',expand=True)
        ttk.Label(f,text='ON-BOARD LIGHTING',style='Title.TLabel').pack(anchor='w')
        ttk.Label(f,text='These effects run in the keyboard firmware; they do not require the app to stay open.',style='Muted.TLabel').pack(anchor='w',pady=(4,22))
        grid=ttk.Frame(f); grid.pack(anchor='w')
        ttk.Label(grid,text='Effect mode').grid(row=0,column=0,sticky='w',pady=10,padx=(0,25))
        self.hw_mode=tk.IntVar(value=int(self.settings.get('hw_mode',1)))
        mode_labels=[f'{i}: {HW_MODE_NAMES[i]}' for i in range(len(HW_MODE_NAMES))]
        self.hw_mode_name=tk.StringVar(value=self._hw_mode_label(self.hw_mode.get()))
        ttk.Combobox(grid,textvariable=self.hw_mode_name,values=mode_labels,state='readonly',width=24).grid(row=0,column=1,sticky='w')
        self.hw_mode_name.trace_add('write',lambda *_:self._on_hw_mode_change())
        ttk.Label(grid,text='Speed').grid(row=1,column=0,sticky='w',pady=10,padx=(0,25)); self.hw_speed=tk.IntVar(value=int(self.settings.get('hw_speed',2))); ttk.Scale(grid,from_=0,to=4,variable=self.hw_speed,orient='horizontal',length=260).grid(row=1,column=1,sticky='w')
        ttk.Label(grid,text='Brightness').grid(row=2,column=0,sticky='w',pady=10,padx=(0,25)); self.hw_bright=tk.IntVar(value=int(self.settings.get('hw_bright',4))); ttk.Scale(grid,from_=0,to=4,variable=self.hw_bright,orient='horizontal',length=260).grid(row=2,column=1,sticky='w')
        ttk.Label(grid,text='Colour mode').grid(row=3,column=0,sticky='w',pady=10,padx=(0,25)); self.hw_color=tk.StringVar(value='multi'); ttk.Combobox(grid,textvariable=self.hw_color,values=['multi','single'],state='readonly',width=12).grid(row=3,column=1,sticky='w')
        self.hw_single='#8b7cff'; ttk.Button(grid,text='Pick single colour',command=self.choose_hw_color).grid(row=3,column=2,padx=10)
        actions=ttk.Frame(f); actions.pack(anchor='w',pady=24)
        ttk.Button(actions,text='Apply hardware effect',style='Accent.TButton',command=self.apply_hardware).pack(side='left')
        ttk.Button(actions,text='Apply brightness',command=self.apply_hardware).pack(side='left',padx=8)
        ttk.Label(f,text='Mode numbers and supported ranges follow the original firmware protocol.',style='Muted.TLabel').pack(anchor='w')

    def _build_rgb_mapping(self):
        f=ttk.Frame(self.tab_mapping,padding=20); f.pack(fill='both',expand=True)
        ttk.Label(f,text='RGB LED MAPPING RECOVERY',style='Title.TLabel').pack(anchor='w')
        ttk.Label(f,text='Enter an MK1300 V2 LED index, test it, then record the physical MK1300 key that lights. This page maps LED indices directly and never writes keyboard keymaps.',style='Muted.TLabel').pack(anchor='w',pady=(4,12))
        self.led_map_rows,self.rgb_profile_serial=load_default_direct_profile()
        self.last_tested_led_index=None
        row=ttk.Frame(f); row.pack(fill='x',pady=6)
        ttk.Label(row,text='MK1300 LED index').pack(side='left'); self.led_index_var=tk.StringVar(value='28'); ttk.Spinbox(row,from_=0,to=MAX_LED_INDEX,textvariable=self.led_index_var,width=7).pack(side='left',padx=5)
        ttk.Button(row,text='Scan HID interfaces',command=self.scan_hid_interfaces).pack(side='left',padx=(12,4))
        ttk.Label(row,text='Test colour').pack(side='left',padx=(12,4)); self.led_test_color='#ff0000'; self.led_swatch=tk.Label(row,text='  Red  ',bg=self.led_test_color,fg='white',padx=10,pady=5); self.led_swatch.pack(side='left')
        ttk.Button(row,text='Choose…',command=self.choose_led_test_color).pack(side='left',padx=5)
        ttk.Button(row,text='Test LED',style='Accent.TButton',command=self.test_rgb_led).pack(side='left',padx=12)
        self.rgb_test_status=ttk.Label(row,text='No LED test sent',style='Muted.TLabel')
        self.rgb_test_status.pack(side='left',padx=8)
        form=ttk.Frame(f); form.pack(fill='x',pady=(10,4))
        ttk.Label(form,text='Physical MK1300 key observed').pack(side='left'); self.physical_key_var=tk.StringVar(value='Esc'); physical_picker=ttk.Combobox(form,textvariable=self.physical_key_var,values=LAYOUT_KEY_IDS,state='readonly',width=20); physical_picker.pack(side='left',padx=5); physical_picker.bind('<<ComboboxSelected>>',lambda _event:self._draw_physical_led_reference())
        ttk.Button(form,text='Record LED → key',command=self.record_rgb_mapping).pack(side='left',padx=8)
        actions=ttk.Frame(f); actions.pack(fill='x',pady=5)
        ttk.Button(actions,text='Import profile…',command=self.import_rgb_profile).pack(side='left')
        ttk.Button(actions,text='Export profile…',command=self.export_rgb_profile).pack(side='left',padx=6)
        ttk.Button(actions,text='Validate profile',command=self.validate_rgb_profile).pack(side='left')
        ttk.Button(actions,text='Apply mapped lighting',style='Accent.TButton',command=self.apply_rgb_mapping).pack(side='right')
        legend=ttk.Frame(f); legend.pack(anchor='w',pady=(4,2))
        for color,label in [('#2d9b58','Physical key confirmed'),('#1b9b91','Not yet mapped')]:
            tk.Label(legend,text='  ',bg=color,width=2).pack(side='left',padx=(0,4))
            ttk.Label(legend,text=label,style='Muted.TLabel').pack(side='left',padx=(0,12))
        self.physical_led_canvas=tk.Canvas(f,bg='#0b0e16',height=270,highlightthickness=0)
        self.physical_led_canvas.pack(fill='x',expand=False,pady=(2,6))
        self.physical_led_canvas.bind('<Configure>',lambda _event:self._draw_physical_led_reference())
        self.physical_led_canvas.bind('<Button-1>',self._physical_led_reference_click)
        self.rgb_map_tree=ttk.Treeview(f,columns=('led','physical','verified'),show='headings',height=8)
        for c,w,title in [('led',150,'MK1300 LED INDEX'),('physical',260,'PHYSICAL KEY'),('verified',180,'STATUS')]: self.rgb_map_tree.heading(c,text=title); self.rgb_map_tree.column(c,width=w,anchor='center')
        self.rgb_map_tree.pack(fill='both',expand=True,pady=(8,4)); self._refresh_rgb_mapping()
        self.rgb_map_tree.bind('<<TreeviewSelect>>',self._direct_map_selected)
        self._draw_physical_led_reference()
        ttk.Label(f,text='The MK1300 does not report its current RGB state. Testing replaces the selected LED colour; reapply your prior lighting effect afterward if needed.',style='Muted.TLabel',wraplength=900).pack(anchor='w')

    def _draw_physical_led_reference(self):
        canvas=getattr(self,'physical_led_canvas',None)
        if canvas is None or not canvas.winfo_exists(): return
        canvas.delete('all')
        width=max(canvas.winfo_width(),800)
        margin=8; gap=4; unit=min((width-2*margin)/15,44); kh=unit
        verified_keys={row['physical_key'] for row in self.led_map_rows if row.get('verified')}
        for i,key in enumerate(KEYBOARD_LAYOUT):
            key_id=LAYOUT_KEY_IDS[i]
            x=margin+key.x*unit; y=8+key.y*(kh+gap)
            w=key.w*unit-gap; h=kh-gap
            fill='#2d9b58' if key_id in verified_keys else '#303746'
            selected=(self.physical_key_var.get()==key_id)
            canvas.create_rectangle(x,y,x+w,y+h,fill=fill,outline=ACCENT if selected else '#50596c',width=2 if selected else 1,tags=('physical-key',str(i)))
            label=key_id.replace('Left ','L ').replace('Right ','R ')
            canvas.create_text(x+w/2,y+h/2,text=label,fill='#f3f5fa',font=('Segoe UI',max(6,int(unit*.19)),'bold'),tags=('physical-key',str(i)))
        canvas.configure(scrollregion=canvas.bbox('all'))

    def _physical_led_reference_click(self,_event):
        canvas=self.physical_led_canvas
        current=canvas.find_withtag('current')
        if not current: return
        tags=canvas.gettags(current[0])
        try: key_index=int(next(tag for tag in tags if tag.isdigit()))
        except (ValueError,IndexError,StopIteration): return
        if 0<=key_index<len(LAYOUT_KEY_IDS):
            self.physical_key_var.set(LAYOUT_KEY_IDS[key_index])
            self._draw_physical_led_reference()

    def _direct_map_selected(self,_event=None):
        selection=self.rgb_map_tree.selection()
        if not selection: return
        try: row=next((item for item in self.led_map_rows if item['led_index']==int(selection[0])),None)
        except (ValueError,IndexError): return
        if row is None: return
        self.led_index_var.set(str(row['led_index']))
        self.physical_key_var.set(row['physical_key'])
        self._draw_physical_led_reference()

    def _refresh_rgb_mapping(self):
        if not hasattr(self,'rgb_map_tree'): return
        self.rgb_map_tree.delete(*self.rgb_map_tree.get_children())
        for row in sorted(self.led_map_rows,key=lambda item:item['led_index']):
            status='Confirmed' if row.get('verified') else 'Unverified'
            self.rgb_map_tree.insert('','end',iid=str(row['led_index']),values=(row['led_index'],row['physical_key'],status))
        self._draw_physical_led_reference()
    def choose_led_test_color(self):
        color=colorchooser.askcolor(self.led_test_color,title='Choose LED test colour')[1]
        if color: self.led_test_color=color; self.led_swatch.configure(bg=color)

    def scan_hid_interfaces(self):
        devices=HIDDriver.enumerate_all()
        lines=[]
        for d in devices:
            def num(key):
                try: return int(d.get(key,0) or 0)
                except (TypeError,ValueError): return 0
            lines.append(f"VID {num('vendor_id'):04X}  PID {num('product_id'):04X}  interface {d.get('interface_number','?')}  usage page {num('usage_page'):04X}  usage {num('usage'):04X}  serial {d.get('serial_number','(not provided)')}  {d.get('manufacturer_string','')} {d.get('product_string','')}".strip())
        if not lines: lines=['No HID interfaces found.']
        lines.append('Report descriptor bytes are not exposed by the current hidapi enumeration backend; usage page/usage above are its parsed interface identifiers.')
        messagebox.showinfo('HID interface discovery','\n'.join(lines))

    def test_rgb_led(self):
        try: index=int(self.led_index_var.get())
        except ValueError: messagebox.showerror('Invalid LED index','Enter an LED index from 0 to 125.'); return
        if not 0<=index<=MAX_LED_INDEX: messagebox.showerror('Invalid LED index',f'Enter an LED index from 0 to {MAX_LED_INDEX}.'); return
        prior=self.last_tested_led_index
        prompt=f'Switch to software UserLight mode and set MK1300 LED index {index} to {self.led_test_color}?'
        if prior is not None and prior!=index:
            prompt+=f' The previous test LED {prior} will be set to black to make this test easier to identify.'
        prompt+=' Current lighting state cannot be restored automatically; reapply your prior effect afterward.'
        if not messagebox.askyesno('Test MK1300 LED index',prompt): return
        rgb=tuple(int(self.led_test_color[i:i+2],16) for i in (1,3,5))
        self.rgb_test_status.configure(text=f'Sending MK1300 LED {index}…')
        response_info={'mode': [], 'led': []}
        def write_test_led():
            response_info['mode']=self.driver.set_oem_light_effect_mode(self.user_light_mode)
            if prior is not None and prior!=index:
                self.driver.set_key_color(prior,0,0,0)
            response_info['led']=self.driver.set_key_color(index,*rgb)
        def test_finished():
            self.last_tested_led_index=index
            count=len(response_info['led'])
            result=(f'LED {index}: HID reply received ({count} bytes); inspect the physical MK1300 key.'
                    if count else f'LED {index}: no HID reply.')
            self.rgb_test_status.configure(text=result)
            self.log(f'Direct MK1300 RGB test: {result}')
        self.run_device(write_test_led,test_finished)

    def record_rgb_mapping(self):
        try: led=int(self.led_index_var.get())
        except ValueError: messagebox.showerror('Invalid LED index','Enter an LED index from 0 to 125.'); return
        if not 0<=led<=MAX_LED_INDEX: messagebox.showerror('Invalid LED index',f'Enter an LED index from 0 to {MAX_LED_INDEX}.'); return
        physical=self.physical_key_var.get()
        if physical not in LAYOUT_KEY_IDS:
            messagebox.showerror('Unknown physical key','Select a key from the MK1300 physical keyboard layout.'); return
        row=next((item for item in self.led_map_rows if item['led_index']==led),None)
        if row is None:
            row={'led_index':led,'physical_key':physical,'verified':True}
            self.led_map_rows.append(row)
        else:
            row.update(physical_key=physical,verified=True)
        self._refresh_rgb_mapping()
        self.log(f'Confirmed direct MK1300 mapping: LED {led} → physical {physical}.')

    def validate_rgb_profile(self):
        seen=set(); errors=[]
        for row in self.led_map_rows:
            led=row.get('led_index')
            if type(led) is not int or not 0<=led<=MAX_LED_INDEX:
                errors.append(f'Invalid LED index: {led!r}')
            elif led in seen:
                errors.append(f'Duplicate LED index {led}')
            seen.add(led)
            if row.get('physical_key') not in LAYOUT_KEY_IDS:
                errors.append(f"Unknown MK1300 physical key: {row.get('physical_key')!r}")
        if errors: messagebox.showerror('Profile has conflicts','\n'.join(errors))
        else: messagebox.showinfo('Profile validation',f'No duplicate LED addresses. {sum(bool(row.get("verified")) for row in self.led_map_rows)} direct LED-to-key mappings are confirmed.')

    def apply_rgb_mapping(self):
        if not self.connected:
            messagebox.showwarning('Connect keyboard','Connect the MK1300 V2 before applying mapped lighting.'); return
        rows=[row for row in self.led_map_rows if row.get('verified')]
        if not rows:
            messagebox.showwarning('No confirmed mappings','Record at least one tested LED index and physical MK1300 key first.'); return
        if not hasattr(self,'current_pattern'):
            messagebox.showinfo('Choose a lighting pattern','Choose a pattern on the Lighting patterns tab first.'); return
        serial=self.driver.device_info.get('serial_number','')
        if self.rgb_profile_serial and serial and self.rgb_profile_serial!=serial:
            messagebox.showerror('Serial mismatch','This direct LED profile belongs to a different keyboard serial number.'); return
        colors={key_id:self.colors[i] for i,key_id in enumerate(LAYOUT_KEY_IDS)}
        caps_on=self._caps_lock_on()
        if caps_on: colors['Caps']=(255,255,255)
        brightness=max(0,min(100,int(self.brightness.get())))/100
        self.software_color_brightness=brightness
        writes=[(int(row['led_index']),tuple(max(0,min(255,int(c*(1.0 if caps_on and row['physical_key']=='Caps' else brightness)))) for c in colors[row['physical_key']])) for row in rows]
        if not messagebox.askyesno('Apply direct MK1300 mapping',
                f'Write the selected pattern to {len(writes)} confirmed MK1300 LED indices using their observed physical keys? Unconfirmed indices will be skipped.\n\n'
                f'Keyboard serial: {serial or "not reported by HID"}. Current lighting state cannot be restored automatically; reapply the previous effect afterward.'):
            return
        def write():
            self.driver.set_oem_light_effect_mode(self.user_light_mode)
            self.software_lighting_active=True
            for led_index,rgb in writes:
                self.driver.set_key_color(led_index,*rgb)
        def applied():
            self._save_caps_monitor_config()
            self.log(f'Applied the selected pattern through {len(writes)} direct MK1300 LED-to-key mappings.')
        self.run_device(write,applied)

    def export_rgb_profile(self):
        path=filedialog.asksaveasfilename(title='Export direct MK1300 LED profile',defaultextension='.json',filetypes=[('JSON profile','*.json')])
        if not path:return
        try:
            serial=self.driver.device_info.get('serial_number','') if self.connected else self.rgb_profile_serial
            payload={'schema_version':1,'device':'ANT Esports MK1300 V2','serial_number':serial,
                     'mapping_kind':'led_index_to_physical_key','layout':'MK1300 V2 physical keyboard',
                     'entries':[{'led_index':row['led_index'],'physical_key':row['physical_key'],'verified':bool(row.get('verified',False))}
                                for row in sorted(self.led_map_rows,key=lambda item:item['led_index'])]}
            with open(path,'w',encoding='utf-8') as stream: json.dump(payload,stream,indent=2,ensure_ascii=False)
            self.rgb_profile_serial=serial
            self.log('Direct MK1300 LED profile exported: '+path)
        except Exception as e: messagebox.showerror('Export failed',str(e))

    def import_rgb_profile(self):
        path=filedialog.askopenfilename(title='Import direct MK1300 LED profile',filetypes=[('JSON profile','*.json')])
        if not path:return
        try:
            with open(path,'r',encoding='utf-8-sig') as stream: payload=json.load(stream)
            if payload.get('schema_version')!=1 or payload.get('mapping_kind')!='led_index_to_physical_key':
                raise ValueError('This profile is not a direct MK1300 LED-index-to-physical-key profile.')
            rows=[]; seen=set()
            for item in payload.get('entries',[]):
                led=item.get('led_index'); physical=str(item.get('physical_key',''))
                if type(led) is not int or not 0<=led<=MAX_LED_INDEX:
                    raise ValueError(f'Invalid LED index for physical key {physical!r}.')
                if led in seen: raise ValueError(f'Duplicate LED index {led}.')
                if physical not in LAYOUT_KEY_IDS: raise ValueError(f'Unknown MK1300 physical key {physical!r}.')
                seen.add(led); rows.append({'led_index':led,'physical_key':physical,'verified':bool(item.get('verified',False))})
            current=self.driver.device_info.get('serial_number','') if self.connected else ''
            serial=str(payload.get('serial_number','') or '')
            if current and serial and current!=serial: raise ValueError(f'Profile serial {serial} does not match connected keyboard serial {current}.')
            self.led_map_rows=rows; self.rgb_profile_serial=serial; self.last_tested_led_index=None
            self._refresh_rgb_mapping(); self.log('Direct MK1300 LED profile imported: '+path)
        except Exception as e: messagebox.showerror('Import failed',str(e))
    def log(self,msg):
        def add():
            if hasattr(self,'log_text'):
                self.log_text.configure(state='normal'); self.log_text.insert('end',str(msg)+'\n'); self.log_text.see('end'); self.log_text.configure(state='disabled')
        if threading.current_thread() is threading.main_thread(): add()
        else: self.post(add)

    def run_device(self,fn,success=None):
        if not self.connected: messagebox.showwarning('Not connected','Connect your MK1300 V2 first.'); return
        def work():
            try:
                self._stop_anims_blocking()
                fn()
                if success: self.post(success)
            except Exception as e:
                message=str(e); self.log('ERROR: '+message); self.post(lambda m=message:messagebox.showerror('Device operation failed',m))
        threading.Thread(target=work,daemon=True).start()

    def connect(self):
        self.connect_btn.configure(state='disabled',text='Connecting…')
        def work():
            try:
                info=self.driver.connect(); self.connected=True
                serial=info.get('serial_number','')
                if not self.rgb_profile_serial: self.rgb_profile_serial=serial
                elif serial and self.rgb_profile_serial!=serial: self.log(f'Warning: loaded RGB/profile serial {self.rgb_profile_serial} differs from connected keyboard {serial}.')
                self.post(lambda:(self.status.configure(text='●  Connected',foreground=GREEN),self.connect_btn.configure(text='Disconnect',state='normal',command=self.disconnect)))
                self.log('Connected: '+str(info))
            except Exception as e:
                message=str(e); self.log('Connection failed: '+message); self.post(lambda m=message:(self.connect_btn.configure(text='Connect keyboard',state='normal'),messagebox.showerror('Connection failed',m)))
        threading.Thread(target=work,daemon=True).start()

    def disconnect(self):
        self.stop_animation(); self._stop_anims_blocking()
        self.driver.disconnect(); self.connected=False; self.software_lighting_active=False; self.status.configure(text='●  Not connected',foreground=MUTED); self.connect_btn.configure(text='Connect keyboard',command=self.connect)

    def _refresh_patterns(self):
        if not hasattr(self,'pattern_list'): return
        q=self.search.get().lower(); cat=self.cat.get(); self.filtered=[p for p in self.patterns if (q in p.name.lower() or q in p.id.lower()) and (cat=='all' or get_category(p.id)==cat)]
        self.pattern_list.delete(0,'end')
        for p in self.filtered: self.pattern_list.insert('end',f'{p.icon}  {p.name}')
        if hasattr(self,'pattern_count'): self.pattern_count.configure(text=f'{len(self.filtered)} of {len(self.patterns)} patterns')

    def _choose_pattern(self,_=None):
        sel=self.pattern_list.curselection()
        if not sel:return
        p=self.filtered[sel[0]]; self.current_pattern=p; self.pattern_name.configure(text=p.name)
        self.colors=[c.to_tuple() for c in p.fn(KEYBOARD_LAYOUT)]; self._draw_keyboard()

    def _draw_to(self,canvas,colors=None):
        if colors is None: colors=self.colors
        canvas.delete('all'); cw=max(canvas.winfo_width(),700); margin=8; gap=5; unit=min((cw-2*margin)/15,48); kh=unit
        for k in KEYBOARD_LAYOUT:
            x=margin+k.x*unit; y=12+k.y*(kh+gap); w=k.w*unit-gap; h=kh-gap
            idx=KEYBOARD_LAYOUT.index(k); color=colors[idx] if len(colors)>idx else (0,0,0)
            if self.software_lighting_active and self._caps_lock_on() and LAYOUT_KEY_IDS[idx]=='Caps': color=(255,255,255)
            fill='#%02x%02x%02x'%color
            canvas.create_rectangle(x,y,x+w,y+h,fill=fill,outline=ACCENT if KEYBOARD_LAYOUT.index(k)==self.selected else '#3a4358',width=2 if KEYBOARD_LAYOUT.index(k)==self.selected else 1,tags=('key',str(KEYBOARD_LAYOUT.index(k))))
            canvas.create_text(x+w/2,y+h/2,text=k.name,fill='white' if sum(color)<400 else '#151827',font=('Segoe UI',max(7,int(unit*.19)),'bold'))

    def _draw_keyboard(self):
        if hasattr(self,'preview'): self.preview.bind('<Configure>',lambda e:self._draw_to(self.preview)); self._draw_to(self.preview)
        if hasattr(self,'paint_canvas'): self.paint_canvas.bind('<Configure>',lambda e:self._draw_to(self.paint_canvas)); self._draw_to(self.paint_canvas)

    def _make_rgb_updates(self, colors, brightness=1.0):
        """Return changed direct RGB commands for mapped physical keys."""
        color_by_key = dict(zip(LAYOUT_KEY_IDS, colors))
        caps_on=self._caps_lock_on()
        if caps_on:
            color_by_key['Caps']=(255,255,255)
        updates=[]
        for row in self.led_map_rows:
            if not row.get('verified'):
                continue
            led = row.get('led_index')
            color = color_by_key.get(row.get('physical_key'))
            if type(led) is not int or not 0 <= led <= MAX_LED_INDEX or color is None:
                continue
            scale=1.0 if caps_on and row.get('physical_key')=='Caps' else brightness
            rgb=tuple(max(0,min(255,int(channel*scale))) for channel in color)
            updates.append((led,*rgb))
        return updates

    def _make_rgb_buffer(self, colors, brightness=1.0):
        """Build the sparse full LED-address buffer for static palettes."""
        rgb = [0] * ((MAX_LED_INDEX + 1) * 3)
        for led,r,g,b in self._make_rgb_updates(colors,brightness):
            offset=led*3
            rgb[offset:offset+3]=[r,g,b]
        return rgb

    def _apply_rgb_buffer(self, rgb):
        # Match the Linux GUI's two-step flow: switch to UserLight first,
        # then write the per-key RGB matrix. Hardware effects otherwise
        # leave the firmware in an animation mode that can ignore RGB writes.
        self.driver.set_hardware_animation(self.user_light_mode, 4)
        self.software_lighting_active=True
        self.driver.set_all_key_colors(rgb, MAX_LED_INDEX+1)

    def apply_pattern_brightness(self):
        if not hasattr(self,'current_pattern'):
            messagebox.showinfo('Choose pattern','Select a lighting pattern first.'); return
        self.apply_pattern()

    def apply_pattern(self):
        if not hasattr(self,'current_pattern'): messagebox.showinfo('Choose pattern','Select a lighting pattern first.'); return
        brightness=max(0,min(100,int(self.brightness.get())))/100
        self.software_color_brightness=brightness
        rgb=self._make_rgb_buffer(self.colors, brightness)
        def write():
            self._apply_rgb_buffer(rgb)
            self._save_caps_monitor_config()
        self.run_device(write,lambda:self.log('Pattern applied; Caps Lock restore colour updated.'))

    def _use_brand_color(self,hexc):
        self.paint=hexc; self.paint_swatch.configure(bg=hexc)

    def _apply_brand_logo(self,name,hexc):
        """Paint a brand's logo across the keys; send it if connected."""
        self._use_brand_color(hexc)
        fn=BRAND_LOGOS.get(name)
        if not fn: return
        self.colors=[c.to_tuple() for c in fn(KEYBOARD_LAYOUT)]; self._draw_keyboard()
        self.software_color_brightness=1.0
        if self.connected:
            rgb=self._make_rgb_buffer(self.colors,1.0)
            def write():
                self._apply_rgb_buffer(rgb)
                self._save_caps_monitor_config()
            self.run_device(write,lambda:self.log(f'{name} logo applied through the loaded RGB mapping; Caps Lock restore colour updated.'))
        else:
            self.log(f'{name} logo painted — connect the keyboard to send it.')

    def lights_off(self):
        """Turn every key black (software off)."""
        self.colors=[(0,0,0) for _ in KEYBOARD_LAYOUT]; self._draw_keyboard()
        self.software_color_brightness=1.0
        if self.connected:
            rgb=self._make_rgb_buffer(self.colors,1.0)
            def write():
                self._apply_rgb_buffer(rgb)
                self._save_caps_monitor_config()
            self.run_device(write,lambda:self.log('Lights off; Caps Lock restore colour updated.'))
        else:
            self.log('Lights off (preview only — connect to turn the keyboard off).')

    def _presets_path(self):
        return os.path.join(CONFIG_DIR,'presets.json')

    def _read_presets(self):
        try:
            with open(self._presets_path(),'r',encoding='utf-8') as fh: return json.load(fh)
        except Exception: return {}

    def _write_presets(self,presets):
        os.makedirs(CONFIG_DIR,exist_ok=True)
        try:
            with open(self._presets_path(),'w',encoding='utf-8') as fh: json.dump(presets,fh,indent=2)
        except Exception as e: self.log('Failed to save presets: '+str(e))

    def save_preset(self):
        name=simpledialog.askstring('Save preset','Name for this colour preset:',parent=self.root)
        if not name: return
        presets=self._read_presets(); presets[name]=[list(c) for c in self.colors]; self._write_presets(presets)
        self.preset_combo.configure(values=list(presets.keys())); self.preset_var.set(name); self.log(f'Preset "{name}" saved.')

    def load_preset(self):
        name=self.preset_var.get(); presets=self._read_presets()
        if name not in presets: messagebox.showinfo('No preset','Choose a preset to load first.'); return
        data=presets[name]
        if len(data)!=len(KEYBOARD_LAYOUT): messagebox.showerror('Preset mismatch','This preset was made for a different key count.'); return
        self.colors=[tuple(int(v) for v in c) for c in data]; self._draw_keyboard(); self.log(f'Preset "{name}" loaded.')

    def delete_preset(self):
        name=self.preset_var.get(); presets=self._read_presets()
        if name in presets:
            del presets[name]; self._write_presets(presets)
            self.preset_combo.configure(values=list(presets.keys())); self.preset_var.set(''); self.log(f'Preset "{name}" deleted.')

    def random_colors(self):
        self.colors=[self._hsv_rgb(random.uniform(0,360),random.uniform(0.6,1.0),random.choice([0.35,0.55,0.8,1.0])) for _ in KEYBOARD_LAYOUT]
        self._draw_keyboard(); self.log('Random colours rolled.')

    def _paint_click(self,event):
        idx=self._hit_key(self.paint_canvas,event.x,event.y)
        if idx is not None:
            self.selected=idx; self.colors[idx]=tuple(int(self.paint[i:i+2],16) for i in (1,3,5)); self.selected_label.configure(text=f'Selected: {KEYBOARD_LAYOUT[idx].name} (matrix index {KEYBOARD_LAYOUT[idx].index})'); self._draw_keyboard()

    def _hit_key(self,canvas,x,y):
        cw=max(canvas.winfo_width(),700); unit=min((cw-16)/15,48); gap=5
        for i,k in enumerate(KEYBOARD_LAYOUT):
            x0=8+k.x*unit; y0=12+k.y*(unit+gap); x1=x0+k.w*unit-gap; y1=y0+unit-gap
            if x0<=x<=x1 and y0<=y<=y1:return i
        return None

    def choose_paint(self):
        c=colorchooser.askcolor(self.paint,title='Choose key colour')[1]
        if c:self.paint=c; self.paint_swatch.configure(bg=c)

    def fill_all(self):
        rgb=tuple(int(self.paint[i:i+2],16) for i in (1,3,5)); self.colors=[rgb for _ in KEYBOARD_LAYOUT]; self._draw_keyboard()

    def clear_colors(self): self.colors=[(0,0,0) for _ in KEYBOARD_LAYOUT]; self._draw_keyboard()

    def apply_custom(self):
        brightness=max(0,min(100,int(self.paint_brightness.get())))/100
        self.software_color_brightness=brightness
        flat=self._make_rgb_buffer(self.colors,brightness)
        def write():
            self._apply_rgb_buffer(flat)
            self._save_caps_monitor_config()
        self.run_device(write,lambda:self.log('Custom colours applied; Caps Lock restore colour updated.'))

    def _build_key_functions(self):
        f=ttk.Frame(self.tab_key_functions,padding=16); f.pack(fill='both',expand=True)
        ttk.Label(f,text='PROFILES, FN LAYER & MACROS',style='Title.TLabel').pack(anchor='w')
        ttk.Label(f,text='Profiles save both hardware key layers, the RGB map and software text macros. Read a layer before editing to preserve its current assignments. Writing a layer changes keyboard input only after you confirm Apply.',style='Muted.TLabel',wraplength=900,justify='left').pack(anchor='w',pady=(3,8))
        profile=ttk.LabelFrame(f,text='Profiles',padding=8); profile.pack(fill='x',pady=4)
        self.control_profile_name=tk.StringVar(value='My MK1300 profile')
        ttk.Label(profile,text='Name').pack(side='left'); ttk.Entry(profile,textvariable=self.control_profile_name,width=24).pack(side='left',padx=5)
        self.hardware_profile_slot=tk.StringVar(value='1')
        ttk.Label(profile,text='On-board slot').pack(side='left',padx=(12,3)); ttk.Combobox(profile,textvariable=self.hardware_profile_slot,values=['1','2','3'],state='readonly',width=4).pack(side='left')
        ttk.Button(profile,text='Activate slot',command=self._activate_hardware_profile).pack(side='left',padx=4)
        ttk.Button(profile,text='Save profile…',command=self._save_control_profile).pack(side='left',padx=(12,4))
        ttk.Button(profile,text='Load profile…',command=self._load_control_profile).pack(side='left',padx=4)

        keys=ttk.LabelFrame(f,text='Hardware key layers',padding=8); keys.pack(fill='x',pady=4)
        row=ttk.Frame(keys); row.pack(fill='x')
        self.edit_layer_var=tk.StringVar(value='Base (Layer 0)')
        self.edit_key_var=tk.StringVar(value=LAYOUT_KEY_IDS[0])
        self.edit_action_var=tk.StringVar(value=ALL_ACTIONS[0].name)
        ttk.Label(row,text='Layer').pack(side='left'); ttk.Combobox(row,textvariable=self.edit_layer_var,values=['Base (Layer 0)','Fn (Layer 1)'],state='readonly',width=18).pack(side='left',padx=4)
        ttk.Label(row,text='Physical key').pack(side='left',padx=(8,2)); ttk.Combobox(row,textvariable=self.edit_key_var,values=LAYOUT_KEY_IDS,state='readonly',width=16).pack(side='left',padx=4)
        ttk.Label(row,text='Action').pack(side='left',padx=(8,2)); ttk.Combobox(row,textvariable=self.edit_action_var,values=[a.name for a in ALL_ACTIONS],state='readonly',width=24).pack(side='left',padx=4)
        actions=ttk.Frame(keys); actions.pack(fill='x',pady=(8,2))
        ttk.Button(actions,text='Assign locally',command=self._assign_key_action).pack(side='left')
        ttk.Button(actions,text='Read selected layer',command=self._read_selected_layer).pack(side='left',padx=5)
        ttk.Button(actions,text='Apply selected layer to keyboard…',style='Accent.TButton',command=self._apply_selected_layer).pack(side='left',padx=5)
        ttk.Button(actions,text='Reset layer locally',command=self._reset_selected_layer).pack(side='left',padx=5)
        self.key_layer_status=ttk.Label(keys,text='Layer assignments are edited locally until Apply is confirmed.',style='Muted.TLabel')
        self.key_layer_status.pack(anchor='w',pady=(4,0))

        macros=ttk.LabelFrame(f,text='Software text macros',padding=8); macros.pack(fill='both',expand=True,pady=4)
        ttk.Label(macros,text='Software text macros type into the focused Windows app. They stay on the PC; assign a shortcut to run one while this app is open. Hotkeys are not swallowed by Windows.',style='Muted.TLabel',wraplength=880,justify='left').pack(anchor='w')
        fields=ttk.Frame(macros); fields.pack(fill='x',pady=5)
        self.macro_name_var=tk.StringVar(); self.macro_text_var=tk.StringVar(); self.macro_hotkey_var=tk.StringVar()
        ttk.Label(fields,text='Name').pack(side='left'); ttk.Entry(fields,textvariable=self.macro_name_var,width=18).pack(side='left',padx=4)
        ttk.Label(fields,text='Shortcut').pack(side='left',padx=(8,2)); ttk.Entry(fields,textvariable=self.macro_hotkey_var,width=16).pack(side='left',padx=4)
        ttk.Label(fields,text='Text').pack(side='left',padx=(8,2)); ttk.Entry(fields,textvariable=self.macro_text_var).pack(side='left',fill='x',expand=True,padx=4)
        buttons=ttk.Frame(macros); buttons.pack(fill='x')
        ttk.Button(buttons,text='Add / update',command=self._save_text_macro).pack(side='left')
        ttk.Button(buttons,text='Delete selected',command=self._delete_text_macro).pack(side='left',padx=5)
        ttk.Button(buttons,text='Run selected',style='Accent.TButton',command=self._run_text_macro).pack(side='left',padx=5)
        self.macro_list=tk.Listbox(macros,height=4,bg=PANEL,fg=FG,selectbackground=ACCENT,relief='flat',highlightthickness=0)
        self.macro_list.pack(fill='both',expand=True,pady=(6,0)); self.macro_list.bind('<<ListboxSelect>>',self._select_text_macro)
        self._refresh_text_macros()

    def _selected_layer_number(self):
        return 1 if self.edit_layer_var.get().startswith('Fn') else 0

    def _assign_key_action(self):
        try: key_index=LAYOUT_KEY_IDS.index(self.edit_key_var.get()); action=next(a for a in ALL_ACTIONS if a.name==self.edit_action_var.get())
        except (ValueError,StopIteration): return
        layer=self._selected_layer_number(); self.layer_mappings[layer][key_index]=action.tuple
        self.key_layer_status.configure(text=f'{self.edit_key_var.get()} → {action.name} assigned locally on Layer {layer}. Apply the layer to write it to the keyboard.')

    def _reset_selected_layer(self):
        layer=self._selected_layer_number(); self.layer_mappings[layer]=get_default_mappings(layer)
        self.key_layer_status.configure(text=f'Layer {layer} reset in this session only; the keyboard was not changed.')

    def _read_selected_layer(self):
        if not self.connected: messagebox.showwarning('Not connected','Connect the keyboard first.'); return
        layer=self._selected_layer_number()
        def work():
            try:
                values=self.driver.get_layout_key_mappings(layer=layer)
                if len(values)==len(KEYBOARD_LAYOUT):
                    self.layer_mappings[layer]=values
                    self.post(lambda:self.key_layer_status.configure(text=f'Read {len(values)} mappings from hardware Layer {layer}.'))
            except Exception as e: self.log('Read key layer failed: '+str(e))
        threading.Thread(target=work,daemon=True).start()

    def _apply_selected_layer(self):
        if not self.connected: messagebox.showwarning('Not connected','Connect the keyboard first.'); return
        layer=self._selected_layer_number()
        if not messagebox.askyesno('Write keyboard layer',f'Write all {len(KEYBOARD_LAYOUT)} key assignments on Layer {layer} to the keyboard? This changes keyboard input mappings.'):
            return
        mappings=list(self.layer_mappings[layer])
        self.run_device(lambda:self.driver.set_all_key_mappings(mappings,layer=layer),lambda:self.key_layer_status.configure(text=f'Layer {layer} mappings written to the keyboard.'))

    def _activate_hardware_profile(self):
        if not self.connected: messagebox.showwarning('Not connected','Connect the keyboard first.'); return
        try: slot=max(0,min(2,int(self.hardware_profile_slot.get())-1))
        except ValueError: return
        if messagebox.askyesno('Activate on-board slot',f'Switch the keyboard to on-board profile slot {slot+1}?'):
            self.run_device(lambda:self.driver.set_current_profile(slot),lambda:self.log(f'Activated on-board profile slot {slot+1}.'))

    def _save_control_profile(self):
        path=filedialog.asksaveasfilename(title='Save MK1300 profile',defaultextension='.json',initialfile=self.control_profile_name.get().strip().replace(' ','_')+'.json',filetypes=[('MK1300 profile','*.json')])
        if not path:return
        payload={'schema_version':1,'device':'ANT Esports MK1300 V2','name':self.control_profile_name.get().strip() or 'MK1300 profile',
                 'serial_number':self.rgb_profile_serial,'layers':{str(layer):[list(row) for row in mappings] for layer,mappings in self.layer_mappings.items()},
                 'hardware_slot':max(0,min(2,int(self.hardware_profile_slot.get())-1)),
                 'rgb_mapping':self.led_map_rows,'macros':self.software_macros}
        try:
            with open(path,'w',encoding='utf-8') as stream: json.dump(payload,stream,indent=2,ensure_ascii=False)
            self.log('Control profile saved: '+path)
        except Exception as e: messagebox.showerror('Save profile failed',str(e))

    def _load_control_profile(self):
        path=filedialog.askopenfilename(title='Load MK1300 profile',filetypes=[('MK1300 profile','*.json'),('JSON','*.json')])
        if not path:return
        try:
            with open(path,'r',encoding='utf-8-sig') as stream: payload=json.load(stream)
            if payload.get('schema_version')!=1 or payload.get('device')!='ANT Esports MK1300 V2': raise ValueError('Not an MK1300 Control Center profile.')
            layers={}
            for layer in (0,1):
                rows=payload.get('layers',{}).get(str(layer),[])
                if len(rows)!=len(KEYBOARD_LAYOUT) or any(len(row)!=4 or any(type(v) is not int or not 0<=v<=255 for v in row) for row in rows): raise ValueError(f'Layer {layer} must contain {len(KEYBOARD_LAYOUT)} four-byte mappings.')
                layers[layer]=[tuple(row) for row in rows]
            serial=str(payload.get('serial_number','') or '')
            current=self.driver.device_info.get('serial_number','') if self.connected else ''
            if serial and current and serial!=current: raise ValueError(f'Profile serial {serial} does not match connected keyboard serial {current}.')
            rgb_rows=payload.get('rgb_mapping',self.led_map_rows); seen_leds=set()
            if not isinstance(rgb_rows,list): raise ValueError('RGB mapping must be a list of LED/key entries.')
            for row in rgb_rows:
                led=row.get('led_index') if isinstance(row,dict) else None
                physical=row.get('physical_key','') if isinstance(row,dict) else ''
                if type(led) is not int or not 0<=led<=MAX_LED_INDEX or physical not in LAYOUT_KEY_IDS: raise ValueError(f'Invalid RGB mapping entry: {row!r}')
                if led in seen_leds: raise ValueError(f'Duplicate RGB LED index {led}.')
                seen_leds.add(led)
            macros=[]
            for macro in payload.get('macros',[]):
                if not isinstance(macro,dict) or not str(macro.get('name','')).strip() or not isinstance(macro.get('text'),str): raise ValueError(f'Invalid text macro entry: {macro!r}')
                hotkey=str(macro.get('hotkey',''))
                if hotkey and not self._parse_macro_hotkey(hotkey): raise ValueError(f'Invalid macro shortcut: {hotkey!r}')
                macros.append({'name':str(macro['name']),'text':macro['text'],'hotkey':hotkey})
            self.layer_mappings=layers; self.led_map_rows=rgb_rows
            self.software_macros=macros
            self.rgb_profile_serial=serial or current; self.control_profile_name.set(str(payload.get('name','MK1300 profile')))
            self.hardware_profile_slot.set(str(max(0,min(2,int(payload.get('hardware_slot',0)))+1)))
            self._refresh_rgb_mapping(); self._refresh_text_macros(); self.log('Control profile loaded locally. Use the layer apply button to write key assignments.')
        except Exception as e: messagebox.showerror('Load profile failed',str(e))

    def _refresh_text_macros(self):
        if not hasattr(self,'macro_list'): return
        self.macro_list.delete(0,'end')
        for item in self.software_macros: self.macro_list.insert('end',item['name']+(f"  [{item['hotkey']}]" if item.get('hotkey') else ''))

    def _save_text_macro(self):
        name=self.macro_name_var.get().strip(); text=self.macro_text_var.get(); hotkey=self.macro_hotkey_var.get().strip()
        if not name or not text: messagebox.showerror('Macro needs a name and text','Enter both a macro name and text.'); return
        if hotkey and not self._parse_macro_hotkey(hotkey): messagebox.showerror('Invalid shortcut','Use a supported chord such as Ctrl+Alt+M or Ctrl+Shift+F2.'); return
        existing=next((i for i,item in enumerate(self.software_macros) if item['name']==name),None)
        item={'name':name,'text':text,'hotkey':hotkey}
        if existing is None: self.software_macros.append(item)
        else: self.software_macros[existing]=item
        self._refresh_text_macros(); self.log(f'Software text macro saved: {name}. Save the profile to keep it between sessions.')

    def _select_text_macro(self,_event=None):
        sel=self.macro_list.curselection()
        if sel and sel[0]<len(self.software_macros):
            item=self.software_macros[sel[0]]; self.macro_name_var.set(item['name']); self.macro_text_var.set(item['text']); self.macro_hotkey_var.set(item.get('hotkey',''))

    def _delete_text_macro(self):
        sel=self.macro_list.curselection()
        if sel:
            self.software_macros.pop(sel[0]); self._refresh_text_macros()

    def _run_text_macro(self):
        sel=self.macro_list.curselection()
        if not sel or sel[0]>=len(self.software_macros): messagebox.showinfo('Select a macro','Select a saved text macro first.'); return
        if sys.platform!='win32': messagebox.showerror('Windows only','Text macro playback requires Windows.'); return
        text=self.software_macros[sel[0]]['text']
        self.root.withdraw()
        self.root.after(500,lambda:self._type_text_macro(text,True))

    @staticmethod
    def _parse_macro_hotkey(hotkey):
        tokens=[part.strip().lower() for part in hotkey.split('+') if part.strip()]
        if len(tokens)<2 or not any(token in {'ctrl','control','alt','shift','win'} for token in tokens): return None
        modifiers={'ctrl','control','alt','shift','win'}
        if len([t for t in tokens if t not in modifiers])!=1 or tokens[-1] in modifiers or any(t not in modifiers for t in tokens[:-1]): return None
        key=tokens[-1]
        if key in modifiers: return None
        if len(key)==1 and key.isalnum(): return tokens
        if key in {'space','tab','enter','escape','esc'}: return tokens
        if key.startswith('f') and key[1:].isdigit() and 1<=int(key[1:])<=12: return tokens
        return None

    def _poll_macro_hotkeys(self):
        if ctypes is None or sys.platform!='win32': return
        get_state=ctypes.windll.user32.GetAsyncKeyState
        modifier_vks={'ctrl':0x11,'control':0x11,'alt':0x12,'shift':0x10,'win':0x5B}
        active=set()
        for index,item in enumerate(self.software_macros):
            tokens=self._parse_macro_hotkey(item.get('hotkey',''))
            if not tokens: continue
            main=tokens[-1]
            vk=modifier_vks.get(main)
            if vk is None:
                if len(main)==1 and main.isalnum(): vk=ord(main.upper())
                elif main in {'space','tab','enter','escape','esc'}: vk={'space':0x20,'tab':0x09,'enter':0x0D,'escape':0x1B,'esc':0x1B}[main]
                elif main.startswith('f') and main[1:].isdigit(): vk=0x70+int(main[1:])-1
            if vk is None: continue
            chord=all((get_state(modifier_vks[t])&0x8000) for t in tokens[:-1]) and bool(get_state(vk)&0x8000)
            if chord:
                active.add(index)
                if index not in self.active_macro_triggers:
                    threading.Thread(target=self._type_text_macro,args=(item['text'],False),daemon=True).start()
        self.active_macro_triggers=active

    def _type_text_macro(self,text,restore_window=False):
        try:
            for unit in (int.from_bytes(text.encode('utf-16-le')[i:i+2],'little') for i in range(0,len(text.encode('utf-16-le')),2)):
                ctypes.windll.user32.keybd_event(0,unit,0x0004,0)
                ctypes.windll.user32.keybd_event(0,unit,0x0004|0x0002,0)
            self.log('Text macro sent to the previously focused Windows application.')
        except Exception as e: self.log('Text macro failed: '+str(e))
        finally:
            if restore_window: self.root.after(50,self.root.deiconify)

    def _hw_mode_label(self,mode):
        if 0<=mode<len(HW_MODE_NAMES): return f'{mode}: {HW_MODE_NAMES[mode]}'
        return f'{mode}: Custom'

    def _on_hw_mode_change(self):
        try: self.hw_mode.set(max(0,min(255,int(self.hw_mode_name.get().split(':')[0]))))
        except (ValueError,IndexError): pass

    def choose_hw_color(self):
        c=colorchooser.askcolor(self.hw_single,title='Hardware effect colour')[1]
        if c:self.hw_single=c

    def apply_hardware(self):
        mode=max(0,min(255,int(self.hw_mode.get()))); speed=max(0,min(4,int(self.hw_speed.get()))); bright=max(0,min(4,int(self.hw_bright.get())))
        hsv=None; cm=0
        if self.hw_color.get()=='single':
            import colorsys
            r,g,b=[int(self.hw_single[i:i+2],16)/255 for i in (1,3,5)]; h,s,v=colorsys.rgb_to_hsv(r,g,b); hsv={'h':round(h*255),'s':round(s*255),'v':round(v*255)}; cm=1
        self.settings.update({'hw_mode':mode,'hw_speed':speed,'hw_bright':bright,'hw_color':self.hw_color.get()}); save_settings(self.settings)
        self.software_lighting_active=False
        self.run_device(lambda:self.driver.set_hardware_animation(mode,bright,speed,cm,hsv=hsv),lambda:self.log('Hardware effect applied.'))

    def _caps_lock_on(self):
        if ctypes is None or sys.platform!='win32': return False
        try: return bool(ctypes.windll.user32.GetKeyState(0x14)&1)
        except Exception: return False

    def _poll_caps_lock(self):
        """Keep Caps Lock's mapped LED white while software-controlled lighting is active."""
        state=self._caps_lock_on()
        if self.last_caps_state is None: self.last_caps_state=state
        elif state!=self.last_caps_state:
            self.last_caps_state=state
            if self.connected and self.software_lighting_active and not self.animation_active:
                row=next((item for item in self.led_map_rows if item.get('verified') and item.get('physical_key')=='Caps'),None)
                if row:
                    index=LAYOUT_KEY_IDS.index('Caps')
                    color=(255,255,255) if state else tuple(int(c*self.software_color_brightness) for c in self.colors[index])
                    threading.Thread(target=lambda:self.driver.set_key_color(int(row['led_index']),*color),daemon=True).start()
        self._poll_macro_hotkeys()
        try: self.root.after(50,self._poll_caps_lock)
        except tk.TclError: pass

    def close(self):
        try:
            self.stop_animation(); self._stop_anims_blocking()
            self.driver.disconnect()
        except Exception:pass
        self.root.destroy()

    def _save_caps_monitor_config(self):
        """Persist the confirmed Caps LED for the optional login monitor."""
        row=next((item for item in self.led_map_rows
                  if item.get('verified') and item.get('physical_key')=='Caps'),None)
        if row is None:
            return
        try:
            os.makedirs(CONFIG_DIR,exist_ok=True)
            brightness=max(0.0,min(1.0,float(self.software_color_brightness)))
            key_index=LAYOUT_KEY_IDS.index('Caps')
            payload={
                'schema_version':1,
                'device':'ANT Esports MK1300 V2',
                'serial_number':self.rgb_profile_serial or self.driver.device_info.get('serial_number',''),
                'led_index':int(row['led_index']),
                'restore_rgb':[int(c*brightness) for c in self.colors[key_index]],
            }
            path=os.path.join(CONFIG_DIR,'caps_monitor.json')
            temporary=path+'.tmp'
            with open(temporary,'w',encoding='utf-8') as stream:
                json.dump(payload,stream,indent=2)
            os.replace(temporary,path)
            self.log(f"Saved Caps restore colour RGB {payload['restore_rgb']} for LED {payload['led_index']}.")
        except Exception as e:
            self.log('Could not save background Caps Lock monitor settings: '+str(e))

if __name__=='__main__':
    root=tk.Tk(); app=MK1300App(root); root.mainloop()



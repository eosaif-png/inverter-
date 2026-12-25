import time
import threading
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.progressbar import ProgressBar
from kivy.clock import Clock
from kivy.core.window import Window
from pysolarmanv5 import PySolarmanV5

Window.clearcolor = (0.07, 0.07, 0.07, 1)

LOGGER_IP = "192.168.100.209"
LOGGER_SERIAL = 3525247181
SLAVE_ID = 1

inv = None
data = {
    "inv_t": 0, "bat_t": 0, "soc": 0, "bat_v": 0, "bat_p": 0,
    "load_w": 0, "grid": False, "volts": [0, 0, 0], "grid_w": 0,
    "smart": False, "smart_w": 0, "pv_power": [0, 0, 0, 0],
    "pv_total": 0, "pv_today": 0, "pv_total_kwh": 0,
    "load_today": 0, "fault": 0, "status": "Connecting..."
}

def connect():
    global inv
    try:
        if inv:
            inv.disconnect()
    except Exception:
        pass
    inv = PySolarmanV5(
        LOGGER_IP, LOGGER_SERIAL,
        port=8899, mb_slave_id=SLAVE_ID,
        verbose=False, auto_reconnect=True, socket_timeout=4
    )

def read_block(start, count, retries=3):
    global inv
    for i in range(retries):
        try:
            return inv.read_holding_registers(register_addr=start, quantity=count)
        except Exception:
            if i == retries - 1:
                connect()
            time.sleep(0.1)
    return [0] * count

def read(addr):
    return read_block(addr, 1)[0]

def signed(v):
    return v - 65536 if v > 32767 else v

def poll_loop():
    global data
    connect()
    while True:
        try:
            inv_t = (read(541) - 1000) / 10
            b = read_block(586, 5)
            bat_t = (b[0] - 1000) / 10
            raw_bv = b[1]
            soc = b[2]
            bat_v = raw_bv / 100.0 if raw_bv > 3000 else raw_bv / 10.0
            bat_p = signed(b[4])

            g = read_block(598, 3)
            volts = [v / 10 for v in g]
            grid = max(volts) > 150

            load_w = signed(read(653))
            smart_w = signed(read(667))
            smart = smart_w > 50

            pv = read_block(672, 12)
            pv_power = [signed(pv[0]), signed(pv[1]), signed(pv[2]), signed(pv[3])]
            pv_total = sum(pv_power)

            grid_w = signed(read(625))
            pv_today = read(108) / 10
            load_today = read(650) / 10
            pv_total_kwh = read(534) / 10
            fault = read(104)

            data.update({
                "inv_t": round(inv_t, 1), "bat_t": round(bat_t, 1),
                "soc": soc, "bat_v": round(bat_v, 1), "bat_p": bat_p,
                "load_w": load_w, "grid": grid,
                "volts": [round(v, 1) for v in volts],
                "grid_w": grid_w, "smart": smart, "smart_w": smart_w,
                "pv_power": pv_power, "pv_total": pv_total,
                "pv_today": round(pv_today, 1),
                "pv_total_kwh": round(pv_total_kwh, 1),
                "load_today": round(load_today, 1), "fault": fault,
                "status": "Live"
            })
        except Exception as e:
            data["status"] = f"Err: {str(e)[:18]}"
        time.sleep(1)

def make_card(title):
    box = BoxLayout(orientation="vertical", padding=8, spacing=4)
    lbl_t = Label(text=title, font_size="12sp", color=(0.7, 0.7, 0.7, 1))
    lbl_v = Label(text="--", font_size="22sp", bold=True, color=(0.3, 0.9, 0.5, 1))
    box.add_widget(lbl_t)
    box.add_widget(lbl_v)
    return box, lbl_v

class DeyeDashboard(BoxLayout):
    def __init__(self, **kw):
        super().__init__(orientation="vertical", padding=12, spacing=10, **kw)

        self.title = Label(text="Deye 3-Phase Live", font_size="20sp", bold=True, size_hint_y=0.07)
        self.add_widget(self.title)

        self.status_lbl = Label(text="Connecting...", font_size="11sp", color=(1, 0.6, 0.2, 1), size_hint_y=0.04)
        self.add_widget(self.status_lbl)

        self.soc_lbl = Label(text="Battery 0%", font_size="16sp", size_hint_y=0.05)
        self.add_widget(self.soc_lbl)
        self.soc_bar = ProgressBar(max=100, value=0, size_hint_y=0.05)
        self.add_widget(self.soc_bar)

        grid = GridLayout(cols=2, spacing=8, size_hint_y=0.68)

        c1, self.v_soc = make_card("SOC %")
        c2, self.v_batv = make_card("Battery Voltage")
        c3, self.v_batp = make_card("Battery Power")
        c4, self.v_load = make_card("Load Power")
        c5, self.v_pv = make_card("PV Total")
        c6, self.v_invt = make_card("Inverter Temp")
        c7, self.v_batt = make_card("Battery Temp")
        c8, self.v_grid = make_card("Grid")

        for c in (c1, c2, c3, c4, c5, c6, c7, c8):
            grid.add_widget(c)

        self.add_widget(grid)

        self.energy_lbl = Label(text="PV Today: -- kWh", font_size="14sp", size_hint_y=0.07)
        self.add_widget(self.energy_lbl)

        Clock.schedule_interval(self.update_ui, 1)

    def update_ui(self, dt):
        d = data
        self.status_lbl.text = d["status"]
        self.soc_lbl.text = f"Battery {d['soc']}%"
        self.soc_bar.value = d["soc"]
        self.v_soc.text = f"{d['soc']}%"
        self.v_batv.text = f"{d['bat_v']} V"
        self.v_batp.text = f"{d['bat_p']} W"
        self.v_load.text = f"{d['load_w']} W"
        self.v_pv.text = f"{d['pv_total']} W"
        self.v_invt.text = f"{d['inv_t']} °C"
        self.v_batt.text = f"{d['bat_t']} °C"
        self.v_grid.text = "ON" if d["grid"] else "OFF"
        self.v_grid.color = (0.3, 0.9, 0.5, 1) if d["grid"] else (0.9, 0.2, 0.2, 1)
        self.energy_lbl.text = f"PV Today: {d['pv_today']} kWh  |  Total: {d['pv_total_kwh']} kWh"

class DeyeApp(App):
    def build(self):
        threading.Thread(target=poll_loop, daemon=True).start()
        return DeyeDashboard()

if __name__ == "__main__":
    DeyeApp().run()
from machine import Pin, PWM
from time import sleep, time, ticks_ms, ticks_diff
from os import listdir, rename
from collections import OrderedDict

but = Pin(9, Pin.IN)

magnet = PWM(Pin(10, Pin.OUT), freq=5000, duty_u16=32768)
attraction = -1  # Magnet Mode(Pulling - (1) or Pushing - (-1))

read_sensor = Pin(4, Pin.IN)

en_clk = Pin(0, Pin.IN, Pin.PULL_UP)  # Channel A (CLK)
en_old_clk = en_clk.value()
en_dt = Pin(1, Pin.IN, Pin.PULL_UP)   # Channel B (DT)
en_sp_step = 5

class End(Exception):
    pass

def get_magnet():
    return magnet.value()

def get_read_sensor():
    return 1 - read_sensor.value()

def get_button():
    return 1 - but.value()

def values_to_text(arr: dict, del1=": ", del2=" | "):
    new_arr = []
    for text, val in arr.items():
        new_arr.append(text.strip() + del1 + str(val))

    return del2.join(new_arr)
    
def set_power(percent):
    return magnet.duty(int(percent / 100 * 1023))

def get_power():
    return int(magnet.duty() / 1023 * 100)

def corrected_power(power):
	return round(min(max(0, power), 100))

def handle_encoder(power, old_clk):
    clk_val = en_clk.value()
    dt_val = en_dt.value()

    if clk_val != old_clk:
        if dt_val != clk_val:
            power += en_sp_step
        else:
            power -= en_sp_step
        
        old_clk = clk_val

    return power, old_clk

def change_main():
    if "main.py" in listdir():
        rename("main.py", "main_example.py")
    else:
        rename("main_example.py", "main.py")


def pressed(was_unpressed, val):
    res = False

    if val and was_unpressed:
        res = True

        was_unpressed = False
    
    if not val:
        was_unpressed = True

    return was_unpressed, res


def on_off():
    was_unpressed = True

    def loop():
        nonlocal was_unpressed

        was_unpressed, perm = pressed(was_unpressed, get_button())
        
        if perm:
            magnet.value(not magnet.value())

        print("MAGNET:", magnet.value())

    return loop


def test():
    summa = 0
    was_unpressed = True
    

    def event_test(gpio):
        print("Count:", read_sensor)

    def loop():
        nonlocal summa, was_unpressed

        was_unpressed, res = pressed(was_unpressed, not read_sensor.value())
        if res:
            summa += 1

        print(summa)

    return loop


def speed_increase(magnet_count=None, _speeding=1):
    # Measure the Interval and the time between magnets... | speeding = (-1, 1)

    timestamp = ticks_ms()
    interval = 0  # The time between the first and the second magnets 
    was_unpressed = True
    
    old_clk = en_clk.value()
    power = 100

    rpm = 0

    def loop(speeding=_speeding, des_speed=0):
        nonlocal interval, was_unpressed, timestamp, rpm, power, old_clk
        
        power, old_clk = handle_encoder(power, old_clk)
        power = corrected_power(power)

        was_unpressed, res = pressed(was_unpressed, get_read_sensor())
        if res:
            interval = ticks_diff(ticks_ms(), timestamp)
            timestamp = ticks_ms()

        if des_speed > rpm and speeding == 0:
            speeding = 1

        speeding *= attraction
        if ticks_diff(ticks_ms(), timestamp) * speeding > interval / 2 * speeding:
            set_power(power)
        else:
            set_power(0)

        rpm = 6e4 / max(interval * magnet_count, 1) if magnet_count and interval else 0

        return OrderedDict([("RPM", round(rpm)), ("Interval", interval), ("MODE", None), ("Power", power)])

    return loop


def speed_controller(magnet_count):
    was_unpressed = True
    speeding = 0
    saved_speed = 0

    _loop = speed_increase(magnet_count, 0)

    def loop():
        nonlocal was_unpressed, speeding, saved_speed
        values = {}

        was_unpressed, res = pressed(was_unpressed, get_button())

        ### WORK
        values = _loop(speeding=speeding, des_speed=saved_speed)
        values["MODE"] = speeding

        if res:
            speeding = speeding + 1 if speeding <= 0 else -1  # Change Mode
            if speeding == 0:
                saved_speed = values["RPM"]  # Save Speed for 0 Mode

        if values["RPM"] <= 42 and speeding == -1:  # Full Stop and program exit
            return 1

        ### PRINTING
        if print_permit:
            print(values_to_text(values))

    return loop
        

print_permit = ticks_ms() % 200 == 0
def main():
    global print_permit

    if not starting():
        return

    _loop = speed_controller(magnet_count=3)
    
    while True:
        if _loop():
            return

        print_permit = ticks_ms() % 200 == 0
    

def starting():
    start_time = time()

    print("Started")
    print(f"PRESS and HOLD the button to continue...")

    elapsed_secs = time() - start_time
    while elapsed_secs < 3:
        elapsed_secs = time() - start_time

        sleep(0.1)

    if get_button():
        print("\nSuccessfully continued")
        return 1


def run():
    try:
        main()
    except (End, KeyboardInterrupt):
        pass

    if isinstance(magnet, PWM):
        set_power(0)

    print("\nEND\n")


if __name__ == '__main__':
    run()



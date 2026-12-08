import time
import minimalmodbus
import serial


# Bus timing: one dead meter must not stall the whole sweep. 1.0 s timeout
# with 2 retries keeps a 13-device sweep under ~60 s even in the worst case.
TIMEOUT_S = 1.0
RETRIES = 2

# Register map shared with main.py so both agree on the sweep cost.
REGISTER_COUNT_POWER = 37
REGISTER_COUNT_GN = 1


def config_modbus(port, slave_address):
    """Open one instrument on the shared bus (caller must close it)."""
    instrument = minimalmodbus.Instrument(port, slave_address)
    instrument.serial.baudrate = 9600
    instrument.serial.bytesize = 8
    instrument.serial.parity = serial.PARITY_EVEN
    instrument.serial.stopbits = 1
    instrument.serial.timeout = TIMEOUT_S
    instrument.close_port_after_each_call = False
    return instrument


def close_instrument(inst):
    """Release the serial port immediately so the next slave never sees Access denied."""
    try:
        if inst is not None and getattr(inst, "serial", None) is not None:
            try:
                if inst.serial.is_open:
                    inst.serial.close()
            except Exception:
                pass
    except Exception:
        pass
    time.sleep(0.05)


def _read_with_retry(fn, label):
    last = None
    for attempt in range(RETRIES + 1):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - bus errors are data, not crashes
            last = e
            msg = str(e)
            # Dead-meter silence is routine: one short line, no traceback spam.
            if "No communication" not in msg and "No response" not in msg:
                import traceback

                print(f"Error {label} (attempt {attempt + 1}): {e}")
                traceback.print_exc()
            time.sleep(0.15 * (attempt + 1))
    if last is not None:
        print(f"Error {label}: {last} (after {RETRIES + 1} attempts)")
    return None


def read_float(RS485, address):
    """Return a rounded float, or None when the meter does not answer.

    None (not 0) is the Grafana contract: gaps stay gaps instead of
    dipping to zero and looking like a real outage.

    Meters without a ground CT answer register 3007 (`Ignd`) with NaN.
    That NaN is normalized to None here so one unpopulated channel can
    never poison a whole 37-field row downstream.
    """

    def _do():
        raw = round(float(RS485.read_float(address)), 3)
        # minimalmodbus returns nan when the register has no live value
        # (observed: Ignd == nan on every meter). Treat as "not reported".
        if raw != raw:  # math.isnan without importing math in hot path
            return None
        try:
            import math as _m
            if not _m.isfinite(raw):
                return None
        except Exception:
            return None
        return raw

    return _read_with_retry(_do, f"read_float @{address}")


def read_long(RS485, address):
    def _do():
        return int(RS485.read_long(address))

    return _read_with_retry(_do, f"read_long @{address}")


# ====================================================
# ========================HVAC========================
def read_input_ahu(RS485, address):
    return _read_with_retry(
        lambda: RS485.read_registers(address, 1, 4),
        f"read_input_ahu @{address}",
    )

def read_registers_ahu(RS485, address):
    return _read_with_retry(
        lambda: RS485.read_registers(address, 1, 3),
        f"read_registers_ahu @{address}",
    )


def read_data_AHU(RS485):
    data_AHU = {}

    data_AHU['power'] = read_registers_ahu(RS485,0) # POWER ON/OFF
    data_AHU['mode'] = read_registers_ahu(RS485,2) # Mode (1:cooling, 2:heating, 3:ventilstion 8:auto)
    data_AHU['set_T'] = read_registers_ahu(RS485,3) # set suhu
    data_AHU['set_H'] = read_registers_ahu(RS485,6) # set humidity

    data_AHU['fat'] = read_input_ahu(RS485,14) # fresh air temperature 14 || 11
    data_AHU['rat'] = read_input_ahu(RS485,15) # return air temperature 15 || 12
    data_AHU['rah'] = read_input_ahu(RS485,18) # return air humidity 18 || 10
    data_AHU['ambient'] = read_input_ahu(RS485,61) # ambient temperature 61 || 33
    data_AHU['cc1'] = read_input_ahu(RS485,86) # arus compressor 1
    data_AHU['cc2'] = read_input_ahu(RS485,87) # arus compressor 2

def read_data(RS485):
    data = {}
    
    data['Vrn'] = read_float(RS485, 3027)  # Vrn
    data['Vsn'] = read_float(RS485, 3029)  # Vsn
    data['Vtn'] = read_float(RS485, 3031)  # Vtn

    data['Irn'] = read_float(RS485, 2999)  # Irn
    data['Isn'] = read_float(RS485, 3001)  # Isn
    data['Itn'] = read_float(RS485, 3003)  # Itn
    data['Inet'] = read_float(RS485, 3005)  # Inet
    data['Ignd'] = read_float(RS485, 3007)  # Ignd

    data['Vrs'] = read_float(RS485, 3019)  # Vrs
    data['Vst'] = read_float(RS485, 3021)  # Vst
    data['Vtr'] = read_float(RS485, 3023)  # Vtr

    data['Vavg'] = read_float(RS485, 3035)  # Vavg
    data['Iavg'] = read_float(RS485, 3009)  # Iavg
    data['PFavg'] = read_float(RS485, 3083)  # PFavg
    data['Frequency'] = read_float(RS485, 3109)  # Frequency

    data['Pr'] = read_float(RS485, 3053)  # Pr  KW
    data['Ps'] = read_float(RS485, 3055)  # Ps
    data['Pt'] = read_float(RS485, 3057)  # Pt
    data['Ptot'] = read_float(RS485, 3059)  # Ptot

    data['Sr'] = read_float(RS485, 3069)  # Sr  KVA
    data['Ss'] = read_float(RS485, 3071)  # Ss
    data['St'] = read_float(RS485, 3073)  # St
    data['Stot'] = read_float(RS485, 3075)  # Stot

    data['Qr'] = read_float(RS485, 3061)  # Qr  KVAR
    data['Qs'] = read_float(RS485, 3063)  # Qs
    data['Qt'] = read_float(RS485, 3065)  # Qt
    data['Qtot'] = read_float(RS485, 3067)  # Qtot
    
    data['PFr'] = read_float(RS485, 3077)  # PFr
    data['PFs'] = read_float(RS485, 3079)  # PFs
    data['PFt'] = read_float(RS485, 3081)  # PFt
    data['PFtot'] = read_float(RS485, 3083)  # PFtot

    data['kWh'] = read_float(RS485, 2699)  # kWh
    data['kVAh'] = read_float(RS485, 2715)  # kVAh
    data['kVARh'] = read_float(RS485, 2707)  # kVARh

    data['thd'] = read_float(RS485, 21321)  # thd (A-B)
    return data


def read_GN(RS485):
    data_NG = {}
    raw = read_long(RS485, 16384)
    data_NG['Vgn'] = (raw / 10.0) if raw is not None else None  # Vgn

    return data_NG 


def display_Voltage_GN(device_id, data):
    print(f'\nDevice ID: {device_id}')
    print('--------------------')
    print(f'Vgn   : {data["Vgn"]} V')


def display_data(device_id, data):
    print(f'\nDevice ID: {device_id}')
    print('--------------------')
    print(f'Vr   : {data["Vrn"]} V')
    print(f'Vs   : {data["Vsn"]} V')
    print(f'Vt   : {data["Vtn"]} V')

    print(f'Ir   : {data["Irn"]} A')
    print(f'Is   : {data["Isn"]} A')
    print(f'It   : {data["Itn"]} A')
    print(f'Inet : {data["Inet"]} A')
    print(f'Ignd : {data["Ignd"]} A')

    print(f'V-RS : {data["Vrs"]} V')
    print(f'V-ST : {data["Vst"]} V')
    print(f'V-RT : {data["Vtr"]} V')

    print(f'Vavg : {data["Vavg"]} V')
    print(f'Iavg : {data["Iavg"]} A')
    print(f'PGavg: {data["PFavg"]} ')
    print(f'freq : {data["Frequency"]} Hz')

    print(f'Pr   : {data["Pr"]} kW')
    print(f'Ps   : {data["Ps"]} kW')
    print(f'Pt   : {data["Pt"]} kW')
    print(f'Ptot : {data["Ptot"]} kW')

    print(f'Sr   : {data["Sr"]} kVA')
    print(f'Sr   : {data["Ss"]} kVA')
    print(f'Sr   : {data["St"]} kVA')
    print(f'Stot : {data["Stot"]} kVA')

    print(f'Qr   : {data["Qr"]} kVAR')
    print(f'Qr   : {data["Qs"]} kVAR')
    print(f'Qr   : {data["Qt"]} kVAR')
    print(f'Qtot : {data["Qtot"]} kVAR')

    print(f'PFr  : {data["PFr"]}')
    print(f'PFs  : {data["PFs"]}')
    print(f'PFt  : {data["PFt"]}')
    print(f'PFtot: {data["PFtot"]}')

    print(f'kWh  : {data["kWh"]} kWh')
    print(f'kVAh : {data["kVAh"]} kVAh')
    print(f'kVARh: {data["kVARh"]} kVARh')

    print(f'thd  : {data["thd"]} %')
    print('--------------------')


def display_ahu (device_id, data_AHU):
    print(f'\nDevice ID: {device_id}')
    print('--------------------')
    print(f'power        : {data_AHU["power"]}')
    print(f'mode         : {data_AHU["mode"]}')
    print(f'set temp     : {data_AHU["set_T"]} °C')    
    print(f'set hum      : {data_AHU["set_H"]} %')

    print(f'fresh air    : {data_AHU["fat"]} °C')
    print(f'return temp  : {data_AHU["rat"]} °C')
    print(f'return hum   : {data_AHU["fat"]} %')
    print(f'ambient temp : {data_AHU["rat"]} °C')
    print(f'arus comp 1  : {data_AHU["fat"]} A')
    print(f'arus comp 2  : {data_AHU["rat"]} A')    
    print('--------------------')
    print("\n")
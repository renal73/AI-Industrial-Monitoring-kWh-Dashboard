import minimalmodbus 
import serial 

# Konfigurasi port serial untuk Modbus RTU 

port = 'COM12'  # Ganti dengan port serial yang sesuai (misalnya 'COM3' pada Windows) 
slave_address = 22       # Alamat perangkat Modbus RTU (slave address) 
baudrate = 9600         # Kecepatan baud rate 
parity = serial.PARITY_EVEN  # Pengaturan parity (None, Even, Odd) 
stopbits = serial.STOPBITS_ONE  # Pengaturan stop bits 
timeout = 1  # Timeout dalam detik 

 

# Membuat objek Modbus RTU client 
instrument = minimalmodbus.Instrument(port, slave_address)  # port, slave_address 
instrument.serial.baudrate = baudrate 
instrument.serial.parity = parity 
instrument.serial.stopbits = stopbits 
instrument.serial.timeout = timeout 

 

# Membaca 1 register (word) dari alamat register tertentu (misalnya alamat 0) 

try: 

    # Alamat register 0, membaca 1 register (16-bit/2 byte) 
    word_value = instrument.read_long(16384)  # address, number of decimals (untuk nilai integer) 
    print(f"Nilai word yang dibaca: {word_value}") 
except Exception as e: 
    print(f"Terjadi kesalahan: {e}") 

 
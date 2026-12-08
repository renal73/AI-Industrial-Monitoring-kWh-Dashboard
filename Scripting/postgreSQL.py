import time
import psycopg2

try:
    # Koneksi ke PostgreSQL
    connection = psycopg2.connect(
        host="localhost",
        database="power_monitoring",
        user="postgres",
        password="0000",
        port="5432"
    )

    cursor = connection.cursor()

    query = """
    INSERT INTO power_meter (
        device_id, Vrn, Vsn, Vtn,
        Irn, Isn, Itn, Inet, Ignd,
        Vrs, Vst, Vtr,
        Vavg, Iavg, PFavg, Frequency,
        Pr, Ps, Pt, Ptot,
        Sr, Ss, St, Stot,
        Qr, Qs, Qt, Qtot,
        PFr, PFs, PFt, PFtot,
        kWh, kVAh, kVARh, thd
    )
    VALUES (
        %s, %s, %s, %s,
        %s, %s, %s, %s, %s,
        %s, %s, %s,
        %s, %s, %s, %s,
        %s, %s, %s, %s,
        %s, %s, %s, %s,
        %s, %s, %s, %s,
        %s, %s, %s, %s,
        %s, %s, %s, %s
    )
    """

    print("Mulai menyimpan data setiap 5 detik...")

    while True:

        # Ganti bagian ini dengan data sensor sebenarnya
        data = (
            "1",        # device_id
            220.8,
            226.3,
            224.8,
            2.57,
            2.45,
            2.86,
            0.0,
            0.0,
            388.6,
            384.9,
            387.2,
            226.3,
            2.26,
            0.96,
            50.0,
            426.2,
            431.2,
            422.9,
            456.9,
            165.3,
            169.8,
            179.3,
            189.6,
            20.63,
            21.3,
            22.8,
            23.2,
            0.89,
            0.91,
            0.90,
            0.90,
            236.9,
            20.36,
            19.36,
            0.2
        )

        cursor.execute(query, data)
        connection.commit()

        print("Data berhasil disimpan.")

        # Tunggu 5 detik
        time.sleep(5)

except KeyboardInterrupt:
    print("\nProgram dihentikan oleh pengguna.")

except Exception as e:
    print("Terjadi kesalahan:")
    print(e)

finally:
    if 'cursor' in locals():
        cursor.close()

    if 'connection' in locals():
        connection.close()

    print("Koneksi ditutup.")
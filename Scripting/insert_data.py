# import mysql.connector
# from db_config import config_db_connection
# import traceback


# def save_to_db(connection, device_id, data):
#     try:
#         cursor = connection.cursor()
#         query = """
#             INSERT INTO power_meter (device_id, Vrn, Vsn, Vtn, Irn,  Isn, Itn, Inet, Ignd, Vrs, Vst, Vtr, Vavg, Iavg, PFavg, Frequency, Pr, Ps, Pt, Ptot, Sr, Ss, St, Stot, Qr, Qs, Qt, Qtot, PFr, PFs, PFt, PFtot, kWh, kVAh, kVARh,thd)
#             VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
#         """

#         cursor.execute(query, (
#             device_id, data['Vrn'],data['Vsn'],data['Vtn'],data['Irn'],data['Isn'],data['Itn'],data['Inet'],data['Ignd'],data['Vrs'],data['Vst'],data['Vtr'],data['Vavg'], data['Iavg'], data['PFavg'], data['Frequency'],data['Pr'],data['Ps'],data['Pt'],data['Ptot'],data['Sr'],data['Ss'],data['St'],data['Stot'],data['Qr'],data['Qs'],data['Qt'],data['Qtot'],data['PFr'],data['PFs'],data['PFt'],data['PFtot'],data['kWh'], data['kVAh'], data['kVARh'], data['thd']
#         ))

#         connection.commit()
#         cursor.close()
    
#     except mysql.connector.Error as err:
#         print(f"Error : {err}")
#         traceback.print_exc()


# def save_to_db_GN(connection, device_id, data):
#     try:
#         cursor = connection.cursor()
#         query = """
#             INSERT INTO safety (device_id, Vgn)
#             VALUES (%s,%s)
#         """

#         cursor.execute(query, (
#             device_id, data['Vgn']
#         ))

#         connection.commit()
#         cursor.close()
    
#     except mysql.connector.Error as err:
#         print(f"Error : {err}")
#         traceback.print_exc()


# import mysql.connector
# import psycopg2
# import traceback


# def save_to_db(connection, device_id, data):
#     """Simpan data ke MySQL"""
#     try:
#         cursor = connection.cursor()

#         query = """
#             INSERT INTO power_meter (
#                 device_id, Vrn, Vsn, Vtn, Irn, Isn, Itn, Inet, Ignd,
#                 Vrs, Vst, Vtr, Vavg, Iavg, PFavg, Frequency,
#                 Pr, Ps, Pt, Ptot, Sr, Ss, St, Stot,
#                 Qr, Qs, Qt, Qtot,
#                 PFr, PFs, PFt, PFtot,
#                 kWh, kVAh, kVARh, thd
#             )
#             VALUES (
#                 %s,%s,%s,%s,%s,%s,%s,%s,%s,
#                 %s,%s,%s,%s,%s,%s,%s,
#                 %s,%s,%s,%s,%s,%s,%s,%s,
#                 %s,%s,%s,%s,
#                 %s,%s,%s,%s,
#                 %s,%s,%s,%s
#             )
#         """

#         cursor.execute(query, (
#             device_id,
#             data['Vrn'], data['Vsn'], data['Vtn'],
#             data['Irn'], data['Isn'], data['Itn'],
#             data['Inet'], data['Ignd'],
#             data['Vrs'], data['Vst'], data['Vtr'],
#             data['Vavg'], data['Iavg'], data['PFavg'],
#             data['Frequency'],
#             data['Pr'], data['Ps'], data['Pt'], data['Ptot'],
#             data['Sr'], data['Ss'], data['St'], data['Stot'],
#             data['Qr'], data['Qs'], data['Qt'], data['Qtot'],
#             data['PFr'], data['PFs'], data['PFt'], data['PFtot'],
#             data['kWh'], data['kVAh'], data['kVARh'],
#             data['thd']
#         ))

#         connection.commit()
#         cursor.close()

#     except mysql.connector.Error as err:
#         print(f"MySQL Error: {err}")
#         traceback.print_exc()


# def save_to_db_GN(connection, device_id, data):
#     """Simpan data GN ke MySQL"""
#     try:
#         cursor = connection.cursor()

#         query = """
#             INSERT INTO safety (device_id, Vgn)
#             VALUES (%s, %s)
#         """

#         cursor.execute(query, (
#             device_id,
#             data['Vgn']
#         ))

#         connection.commit()
#         cursor.close()

#     except mysql.connector.Error as err:
#         print(f"MySQL Error: {err}")
#         traceback.print_exc()


# # ==========================================================
# # PostgreSQL
# # ==========================================================

# def save_to_postgresql(connection, device_id, data):
#     """Simpan data Power Meter ke PostgreSQL"""
#     try:
#         cursor = connection.cursor()

#         query = """
#             INSERT INTO power_meter (
#                 device_id, Vrn, Vsn, Vtn, Irn, Isn, Itn, Inet, Ignd,
#                 Vrs, Vst, Vtr, Vavg, Iavg, PFavg, Frequency,
#                 Pr, Ps, Pt, Ptot, Sr, Ss, St, Stot,
#                 Qr, Qs, Qt, Qtot,
#                 PFr, PFs, PFt, PFtot,
#                 kWh, kVAh, kVARh, thd
#             )
#             VALUES (
#                 %s,%s,%s,%s,%s,%s,%s,%s,%s,
#                 %s,%s,%s,%s,%s,%s,%s,
#                 %s,%s,%s,%s,%s,%s,%s,%s,
#                 %s,%s,%s,%s,
#                 %s,%s,%s,%s,
#                 %s,%s,%s,%s
#             )
#         """

#         cursor.execute(query, (
#             device_id,
#             data['Vrn'], data['Vsn'], data['Vtn'],
#             data['Irn'], data['Isn'], data['Itn'],
#             data['Inet'], data['Ignd'],
#             data['Vrs'], data['Vst'], data['Vtr'],
#             data['Vavg'], data['Iavg'], data['PFavg'],
#             data['Frequency'],
#             data['Pr'], data['Ps'], data['Pt'], data['Ptot'],
#             data['Sr'], data['Ss'], data['St'], data['Stot'],
#             data['Qr'], data['Qs'], data['Qt'], data['Qtot'],
#             data['PFr'], data['PFs'], data['PFt'], data['PFtot'],
#             data['kWh'], data['kVAh'], data['kVARh'],
#             data['thd']
#         ))

#         connection.commit()
#         cursor.close()

#     except psycopg2.Error as err:
#         print(f"PostgreSQL Error: {err}")
#         traceback.print_exc()


# def save_to_postgresql_GN(connection, device_id, data):
#     """Simpan data Safety ke PostgreSQL"""
#     try:
#         cursor = connection.cursor()

#         query = """
#             INSERT INTO safety (device_id, Vgn)
#             VALUES (%s, %s)
#         """

#         cursor.execute(query, (
#             device_id,
#             data['Vgn']
#         ))

#         connection.commit()
#         cursor.close()

#     except psycopg2.Error as err:
#         print(f"PostgreSQL Error: {err}")
#         traceback.print_exc()





import math

import mysql.connector
import psycopg2
import traceback


# Columns the meter legitimately leaves unpopulated: no ground CT is wired on
# any of the 13 meters, so register 3007 (`Ignd`) always reads NaN. Storing
# NULL keeps the Grafana contract (gap = N/A, never fake 0) and keeps the
# panel online. Every other channel is still a real measurement: dropping to
# NULL there would hide real outages, so only `Ignd` is optional.
OPTIONAL_NULL_COLUMNS = frozenset({'Ignd'})

# `power_meter.thd` is `real NOT NULL` with no default: the DB rejects NULL
# there. The meter does report THD (register 21321), so a missing read is a
# transient bus error — 0 would corrupt power-quality KPIs. Raise instead of
# guessing so the sweep logs `save:` and retries next cycle.
REQUIRED_COLUMNS = frozenset({'thd'})


def safe(value):
    """Ganti None menjadi 0 (dipakai hanya untuk kolom legacy non-null)."""
    return 0 if value is None else value


def clean_value(key, value):
    """Map one reading to a DB-safe value.

    - `Ignd` (optional): None/NaN/Inf -> None (NULL, shown as N/A).
    - every other power_meter column: must be finite, else ValueError so the
      row is skipped loudly instead of storing a fake 0.
    """
    if key in OPTIONAL_NULL_COLUMNS:
        if value is None:
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        return None if not math.isfinite(number) else value
    if value is None:
        raise ValueError(f"missing required column {key!r} (no fake 0)")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"non-numeric column {key!r}: {value!r}")
    if not math.isfinite(number):
        raise ValueError(f"non-finite column {key!r}: {value!r}")
    return value


def save_to_db(connection, device_id, data):
    """Simpan data ke MySQL"""
    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            INSERT INTO power_meter (
                device_id, Vrn, Vsn, Vtn, Irn, Isn, Itn, Inet, Ignd,
                Vrs, Vst, Vtr, Vavg, Iavg, PFavg, Frequency,
                Pr, Ps, Pt, Ptot, Sr, Ss, St, Stot,
                Qr, Qs, Qt, Qtot,
                PFr, PFs, PFt, PFtot,
                kWh, kVAh, kVARh, thd
            )
            VALUES (
                %s,%s,%s,%s,%s,%s,%s,%s,%s,
                %s,%s,%s,%s,%s,%s,%s,
                %s,%s,%s,%s,%s,%s,%s,%s,
                %s,%s,%s,%s,
                %s,%s,%s,%s,
                %s,%s,%s,%s
            )
        """

        values = (
            device_id,
            safe(data.get('Vrn')),
            safe(data.get('Vsn')),
            safe(data.get('Vtn')),
            safe(data.get('Irn')),
            safe(data.get('Isn')),
            safe(data.get('Itn')),
            safe(data.get('Inet')),
            safe(data.get('Ignd')),
            safe(data.get('Vrs')),
            safe(data.get('Vst')),
            safe(data.get('Vtr')),
            safe(data.get('Vavg')),
            safe(data.get('Iavg')),
            safe(data.get('PFavg')),
            safe(data.get('Frequency')),
            safe(data.get('Pr')),
            safe(data.get('Ps')),
            safe(data.get('Pt')),
            safe(data.get('Ptot')),
            safe(data.get('Sr')),
            safe(data.get('Ss')),
            safe(data.get('St')),
            safe(data.get('Stot')),
            safe(data.get('Qr')),
            safe(data.get('Qs')),
            safe(data.get('Qt')),
            safe(data.get('Qtot')),
            safe(data.get('PFr')),
            safe(data.get('PFs')),
            safe(data.get('PFt')),
            safe(data.get('PFtot')),
            safe(data.get('kWh')),
            safe(data.get('kVAh')),
            safe(data.get('kVARh')),
            safe(data.get('thd'))
        )

        cursor.execute(query, values)
        connection.commit()

    except mysql.connector.Error as err:
        connection.rollback()
        print("MySQL Error:", err)
        traceback.print_exc()

    finally:
        if cursor:
            cursor.close()


def save_to_db_GN(connection, device_id, data):
    """Simpan data GN ke MySQL"""
    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            INSERT INTO safety (device_id, Vgn)
            VALUES (%s, %s)
        """

        cursor.execute(query, (
            device_id,
            safe(data.get("Vgn"))
        ))

        connection.commit()

    except mysql.connector.Error as err:
        connection.rollback()
        print("MySQL Error:", err)
        traceback.print_exc()

    finally:
        if cursor:
            cursor.close()


# ==========================================================
# PostgreSQL
# ==========================================================

def save_to_postgresql(connection, device_id, data):
    """Simpan data Power Meter ke PostgreSQL.

    `Ignd` yang tidak dilaporkan meter (tidak ada ground CT -> NaN/None)
    disimpan sebagai NULL (dashboard tampil N/A, panel tetap online).
    Kolom lain wajib finite: kalau ada yang hilang, ValueError dibangkitkan
    supaya sweep mencatat `save:` dan retry siklus berikut, bukan simpan 0
    palsu.
    """

    cursor = None
    values = None

    try:
        cleaned = {k: clean_value(k, data.get(k)) for k in (
            'Vrn', 'Vsn', 'Vtn', 'Irn', 'Isn', 'Itn', 'Inet', 'Ignd',
            'Vrs', 'Vst', 'Vtr', 'Vavg', 'Iavg', 'PFavg', 'Frequency',
            'Pr', 'Ps', 'Pt', 'Ptot', 'Sr', 'Ss', 'St', 'Stot',
            'Qr', 'Qs', 'Qt', 'Qtot',
            'PFr', 'PFs', 'PFt', 'PFtot',
            'kWh', 'kVAh', 'kVARh', 'thd',
        )}

        cursor = connection.cursor()

        query = """
            INSERT INTO power_meter (
                device_id, Vrn, Vsn, Vtn, Irn, Isn, Itn, Inet, Ignd,
                Vrs, Vst, Vtr, Vavg, Iavg, PFavg, Frequency,
                Pr, Ps, Pt, Ptot, Sr, Ss, St, Stot,
                Qr, Qs, Qt, Qtot,
                PFr, PFs, PFt, PFtot,
                kWh, kVAh, kVARh, thd
            )
            VALUES (
                %s,%s,%s,%s,%s,%s,%s,%s,%s,
                %s,%s,%s,%s,%s,%s,%s,
                %s,%s,%s,%s,%s,%s,%s,%s,
                %s,%s,%s,%s,
                %s,%s,%s,%s,
                %s,%s,%s,%s
            )
        """

        values = (
            device_id,
            cleaned['Vrn'],
            cleaned['Vsn'],
            cleaned['Vtn'],
            cleaned['Irn'],
            cleaned['Isn'],
            cleaned['Itn'],
            cleaned['Inet'],
            cleaned['Ignd'],
            cleaned['Vrs'],
            cleaned['Vst'],
            cleaned['Vtr'],
            cleaned['Vavg'],
            cleaned['Iavg'],
            cleaned['PFavg'],
            cleaned['Frequency'],
            cleaned['Pr'],
            cleaned['Ps'],
            cleaned['Pt'],
            cleaned['Ptot'],
            cleaned['Sr'],
            cleaned['Ss'],
            cleaned['St'],
            cleaned['Stot'],
            cleaned['Qr'],
            cleaned['Qs'],
            cleaned['Qt'],
            cleaned['Qtot'],
            cleaned['PFr'],
            cleaned['PFs'],
            cleaned['PFt'],
            cleaned['PFtot'],
            cleaned['kWh'],
            cleaned['kVAh'],
            cleaned['kVARh'],
            cleaned['thd']
        )

        cursor.execute(query, values)
        connection.commit()

    except psycopg2.Error as err:

        # WAJIB
        connection.rollback()

        print("=" * 60)
        print("POSTGRESQL ERROR")
        print(err)

        print("\nVALUES:")
        print(values)

        traceback.print_exc()

    finally:
        if cursor:
            cursor.close()


def save_to_postgresql_GN(connection, device_id, data):
    """Simpan data Safety ke PostgreSQL"""

    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            INSERT INTO safety (device_id, Vgn)
            VALUES (%s, %s)
        """

        cursor.execute(query, (
            device_id,
            safe(data.get("Vgn"))
        ))

        connection.commit()

    except psycopg2.Error as err:

        connection.rollback()

        print("POSTGRESQL ERROR")
        print(err)
        traceback.print_exc()

    finally:
        if cursor:
            cursor.close()
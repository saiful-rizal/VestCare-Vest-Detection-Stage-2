import argparse
import sys
def fix_gps_sensor_prioritas(lat_sensor=None, lng_sensor=None, lat_phone=None, lng_phone=None):
    sensor_valid = lat_sensor is not None and lng_sensor is not None
    if sensor_valid:
        return {
            "lat": float(lat_sensor),
            "lng": float(lng_sensor),
        }
    elif lat_phone is not None and lng_phone is not None:
        return {
            "lat": float(lat_phone),
            "lng": float(lng_phone),
        }
    else:
        # Tidak ada data GPS sama sekali
        return None


def main():
    parser = argparse.ArgumentParser(description="GPS fallback program")
    parser.add_argument("--sensor", type=str, help="Data GPS sensor dalam format lat,lng (contoh: -6.200000,106.833333)")
    parser.add_argument("--phone", type=str, help="Data GPS phone dalam format lat,lng (contoh: -6.200000,106.833333)")

    args = parser.parse_args()

    # Parse sensor data
    lat_sensor = None
    lng_sensor = None
    if args.sensor:
        parts = args.sensor.split(",")
        if len(parts) == 2:
            lat_sensor = float(parts[0].strip())
            lng_sensor = float(parts[1].strip())

    # Parse phone data
    lat_phone = None
    lng_phone = None
    if args.phone:
        parts = args.phone.split(",")
        if len(parts) == 2:
            lat_phone = float(parts[0].strip())
            lng_phone = float(parts[1].strip())

    # Dapatkan koordinat GPS dengan logika fallback
    koordinat = fix_gps_sensor_prioritas(
        lat_sensor=lat_sensor,
        lng_sensor=lng_sensor,
        lat_phone=lat_phone,
        lng_phone=lng_phone,
    )

    if koordinat is None:
        print("Tidak dapat menentukan koordinat GPS. Pastikan ada data sensor atau phone yang valid.", file=sys.stderr)
        sys.exit(1)

    # Output koordinat tanpa menjelaskan data koordinat dari mana
    # Output format: latitude longitude
    print(f"{koordinat['lat']},{koordinat['lng']}")


if __name__ == "__main__":
    main()
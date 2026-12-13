
import airsim
import time

VEHICLE = "Drone1"
SPEED = 1.5
ALTITUDE = -3.0

client = airsim.MultirotorClient()
client.confirmConnection()

# Prendre le contrôle du drone
client.enableApiControl(True, vehicle_name=VEHICLE)
client.armDisarm(True, vehicle_name=VEHICLE)

print("Decollage...")
client.takeoffAsync(vehicle_name=VEHICLE).join()

client.moveToZAsync(
    ALTITUDE, 1, vehicle_name=VEHICLE
).join()

# Parcours d'inspection : coordonnées NED
waypoints = [
    (0, -8, ALTITUDE),
    (-7, -7, ALTITUDE),
    (-7, 0, ALTITUDE),
    (-7, 7, ALTITUDE),
    (0, 8, ALTITUDE),
    (7, 7, ALTITUDE),
    (7, 0, ALTITUDE),
    (7, -7, ALTITUDE),
    (0, -8, ALTITUDE),
]

print("\nDebut de la patrouille")

for i, (x, y, z) in enumerate(waypoints, 1):
    print(f"Point {i}/{len(waypoints)} : X={x}, Y={y}, Z={z}")

    client.moveToPositionAsync(
        x, y, z,
        SPEED,
        vehicle_name=VEHICLE
    ).join()

    client.hoverAsync(vehicle_name=VEHICLE).join()
    time.sleep(1)

print("\nPatrouille terminee")

client.hoverAsync(vehicle_name=VEHICLE).join()
client.landAsync(vehicle_name=VEHICLE).join()

client.armDisarm(False, vehicle_name=VEHICLE)
client.enableApiControl(False, vehicle_name=VEHICLE)

print("Drone pose avec succes.")

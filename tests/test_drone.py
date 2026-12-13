
import airsim
import time

client = airsim.MultirotorClient()
client.confirmConnection()

client.enableApiControl(True, vehicle_name="Drone1")
client.armDisarm(True, vehicle_name="Drone1")

client.takeoffAsync(vehicle_name="Drone1").join()

# Avancer de 2 mètres
client.moveToPositionAsync(
    0, 2, -2,
    1,
    vehicle_name="Drone1"
).join()

time.sleep(2)

client.hoverAsync(vehicle_name="Drone1").join()

print("Test de déplacement terminé")

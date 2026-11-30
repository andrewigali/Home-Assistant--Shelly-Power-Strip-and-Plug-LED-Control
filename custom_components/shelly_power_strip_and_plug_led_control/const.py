"""Constants for Shelly Power Strip LED Control."""
from datetime import timedelta

DOMAIN = "shelly_power_strip_and_plug_led_control"
SCAN_INTERVAL = timedelta(seconds=15)
LED_SWITCH_KEY = "switch:0"
CONF_COMPONENT = "component"
COMPONENTS = ("POWERSTRIP_UI", "PLUGS_UI")

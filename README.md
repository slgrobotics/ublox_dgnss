Back to [Main Project Home](https://github.com/slgrobotics/articubot_one/wiki)

-----------------------

# ublox-dgnss

> This branch is focused on fixing bugs and works with my robots. See [this guide](https://github.com/slgrobotics/articubot_one/blob/lyrical/scripts/u-blox/README.md) for details.

**Contents:**

- [What is this package for?](#what-is-this-package-for)
- [Receiver support and USB setup](#receiver-support-and-usb-setup)
- [ZED-X20P/X20D support](#zed-x20px20d-support)
- [Start commands](#start-commands)
- [Services](#services)
- [Parameters](#parameters)
  - [UBX Parameters](#ubx-parameters)
  - [Device Identification Parameters](#device-identification-parameters)
- [ROS2 UBX NAV Messages](#ros2-ubx-nav-messages)
- [ROS2 NAVSATFIX Messages](#ros2-navsatfix-messages)
- [NTRIP Client - RTCM messages](#ntrip-client---rtcm-messages)
- [Fixed Base and Rover](#fixed-base-and-rover)
- [Moving Base and Rover](#moving-base-and-rover)
- [Helpful tips](#helpful-tips)
  - [Did the F9 device receive and use the RTCM data?](#did-the-f9-device-receive-and-use-the-rtcm-data)
  - [Was a high precision location calculated?](#was-a-high-precision-location-calculated)
  - [How precise is my solution?](#how-precise-is-my-solution)

-------------

## What is this package for?

A robot following a path needs to know where it is. Satellite signals alone can put it a few meters off course. A second receiver at a known location can help by sending corrections. That receiver is called the **base station**. The receiver on the robot is the **rover**.

This driver connects a u-blox receiver to ROS 2 over USB. It can pass corrections to the rover and share the position it calculates with the rest of the robot. For example, a robot can use that position to follow the same row of a field on each trip.

## Receiver support and USB setup

The driver uses the u-blox UBX protocol for high-precision positioning. It supports a fixed base station and a moving rover, as well as a moving base station.

RTCM messages can be delivered externally. Alternatively, `ntrip_client_node` can retrieve RTCM messages from an NTRIP caster and publish them on `/ntrip_client/rtcm`, where `ublox_dgnss_node` receives them.

Work has started on SPARTN support. Basic commands are available to enable it on the device and to confirm that the messages are being used (when delivered to the device).

This driver supports multiple u-blox device families, including ZED-F9P, ZED-F9R, and X20P connected via USB under Ubuntu 22.04/24.04/26.04. The driver uses libusb API 1.0 and automatically adapts to different USB architectures (CDC-ACM for the F9 family, Vendor-Specific for X20P).

This release works with Rolling, Kilted, Jazzy and Humble.

You may need to add the following udev rules to `/etc/udev/rules.d/99-ublox-gnss.rules`.

```
# UBLOX ZED-F9P/F9R (CDC-ACM)
ATTRS{idVendor}=="1546", ATTRS{idProduct}=="01a9", MODE="0666", GROUP="plugdev", ENV{ID_MM_DEVICE_IGNORE}="1"

# UBLOX ZED-X20P (CDC-ACM) - SUPPORTED
ATTRS{idVendor}=="1546", ATTRS{idProduct}=="01ab", MODE="0666", GROUP="plugdev", ENV{ID_MM_DEVICE_IGNORE}="1"
# UBLOX X20P UART1 (Vendor-Specific) - NOT SUPPORTED
ATTRS{idVendor}=="1546", ATTRS{idProduct}=="050c", MODE="0666", GROUP="plugdev", ENV{ID_MM_DEVICE_IGNORE}="1"
# UBLOX X20P UART2 (Vendor-Specific) - NOT SUPPORTED
ATTRS{idVendor}=="1546", ATTRS{idProduct}=="050d", MODE="0666", GROUP="plugdev", ENV{ID_MM_DEVICE_IGNORE}="1"
```

This driver follows the UBX standards used for the ZED-X20P/F9P/F9R as documented in the [X20P integration manual](https://content.u-blox.com/sites/default/files/documents/ZED-X20P_IntegrationManual_UBXDOC-963802114-12901.pdf) and [X20P interface description](https://content.u-blox.com/sites/default/files/documents/u-blox-20-HPG-2.00_InterfaceDescription_UBXDOC-304424225-19888.pdf). Earlier manual versions are available on the u-blox website.

It implements a subset of the specification related to achieving high-precision output as a rover and base station. u-center can be used to alter settings. Any configuration parameter changed by this driver will be applied only in RAM. Upon a restart (hot, cold or warm) or when you reconnect the USB device, the configuration stored in the driver will be sent to the device.

## ZED-X20P/X20D support

The F9P and X20P share most UBX message specifications. On the X20P, `/ubx_rxm_rtcm` has been deprecated in favor of `/ubx_rxm_cor`.

The X20D firmware is older than the X20P firmware and includes a new message, `UBX-NAV-DAHEADING`.
I have implemented the initial changes but am unable to test them directly.

**⚠️ Important: X20P/X20D Interface Limitations**

The X20P device presents multiple USB interfaces:
- **✅ Main Interface (0x01ab)**: Fully supported with F9P/F9R compatibility
- **❌ UART1 Interface (0x050c)**: Not currently supported
- **❌ UART2 Interface (0x050d)**: Not currently supported

**Use only the main X20P interface (0x01ab) for full functionality.** See [GitHub Issue #48](https://github.com/aussierobots/ublox_dgnss/issues/48) for technical details.

Two launch files provide 25 Hz output for the X20P main interface.

```zsh
ros2 launch ublox_dgnss ublox_x20p_rover_hpposllh.launch.py
```

```zsh
ros2 launch ublox_dgnss ublox_x20p_rover_hpposllh_navsatfix.launch.py
```

The generic rover launch file defaults to `F9P`. To select the ZED-X20P main USB interface, pass the lowercase launch argument `device_family` directly after the filename.

```zsh
ros2 launch ublox_dgnss ublox_rover_hpposllh.launch.py device_family:=X20P
```

## Start commands

There are multiple ways to start the node. The node supports composition and also comes with a standalone executable. This example turns off NMEA output at startup.

``` zsh
ros2 run ublox_dgnss_node ublox_dgnss_node --ros-args -p CFG_USBOUTPROT_NMEA:=False
```

You can set parameters at launch. These examples request high-precision position data in ECEF or LLH coordinates.

``` zsh
ros2 launch ublox_dgnss ublox_rover_hpposecef.launch.py
```

``` zsh
ros2 launch ublox_dgnss ublox_rover_hpposllh.launch.py
```

## Services

Four services let you reset the odometer or perform a cold, warm or hot start.

``` zsh
ros2 service call /ublox_dgnss/reset_odo ublox_ubx_interfaces/srv/ResetODO
```

``` zsh
ros2 service call /ublox_dgnss/cold_start ublox_ubx_interfaces/srv/ColdStart '{reset_type: 1}'
```

``` zsh
ros2 service call /ublox_dgnss/warm_start ublox_ubx_interfaces/srv/WarmStart '{reset_type: 1}'
```

``` zsh
ros2 service call /ublox_dgnss/hot_start ublox_ubx_interfaces/srv/HotStart '{reset_type: 1}'
```

## Parameters

Parameter values can be set at any time or passed when the node starts.

``` zsh
ros2 param set /ublox_dgnss CFG_RATE_NAV 2
```

You can also retrieve the current value.

``` zsh
ros2 param get /ublox_dgnss CFG_RATE_NAV
```

### UBX Parameters

The following parameters may be set. This is a subset of the full UBX Gen 9 configuration parameter list.

Values will be as described in the integration manual (without scaling applied). Setting a `CFG_MSGOUT_*` parameter to a value greater than zero enables publication of the corresponding message from `ublox_ubx_msgs`.

    CFG_I2COUTPROT_NMEA
    CFG_INFMSG_NMEA_USB
    CFG_INFMSG_UBX_USB
    CFG_MSGOUT_UBX_NAV_CLOCK_USB
    CFG_MSGOUT_UBX_NAV_COV_USB
    CFG_MSGOUT_UBX_NAV_DOP_USB
    CFG_MSGOUT_UBX_NAV_EOE_USB
    CFG_MSGOUT_UBX_NAV_HPPOSECEF_USB
    CFG_MSGOUT_UBX_NAV_HPPOSLLH_USB
    CFG_MSGOUT_UBX_NAV_ODO_USB
    CFG_MSGOUT_UBX_NAV_ORB_USB
    CFG_MSGOUT_UBX_NAV_SAT_USB
    CFG_MSGOUT_UBX_NAV_SIG_USB
    CFG_MSGOUT_UBX_NAV_POSECEF_USB
    CFG_MSGOUT_UBX_NAV_POSLLH_USB
    CFG_MSGOUT_UBX_NAV_PVT_USB
    CFG_MSGOUT_UBX_NAV_RELPOSNED_USB
    CFG_MSGOUT_UBX_NAV_STATUS_USB
    CFG_MSGOUT_UBX_NAV_TIMEUTC_USB
    CFG_MSGOUT_UBX_NAV_VELECEF_USB
    CFG_MSGOUT_UBX_NAV_VELNED_USB
    CFG_MSGOUT_UBX_RXM_COR_USB
    CFG_MSGOUT_UBX_RXM_RTCM_USB
    CFG_MSGOUT_UBX_RXM_MEASX_USB
    CFG_MSGOUT_UBX_RXM_RAWX_USB
    CFG_MSGOUT_UBX_RXM_SPARTN_USB
    CFG_MSGOUT_UBX_MON_COMMS_USB
    CFG_MSGOUT_UBX_ESF_MEAS_USB
    CFG_MSGOUT_UBX_ESF_STATUS_USB
    CFG_MSGOUT_UBX_SEC_SIG_USB
    CFG_MSGOUT_UBX_SEC_SIGLOG_USB
    CFG_NAVHPG_DGNSSMODE
    CFG_NAVSPG_DYNMODEL
    CFG_NAVSPG_FIXMODE
    CFG_NAVSPG_INIFIX3D
    CFG_NAVSPG_UTCSTANDARD
    CFG_ODO_COGLPGAIN
    CFG_ODO_COGMAXPOSACC
    CFG_ODO_COGMAXSPEED
    CFG_ODO_OUTLPCOG
    CFG_ODO_OUTLPVEL
    CFG_ODO_PROFILE
    CFG_ODO_USE_COG
    CFG_ODO_USE_ODO
    CFG_ODO_VALLPGAIN
    CFG_RATE_MEAS
    CFG_RATE_NAV
    CFG_RATE_TIMEREF
    CFG_TMODE_MODE
    CFG_TMODE_POS_TYPE
    CFG_UART1INPROT_NMEA
    CFG_UART1INPROT_RTCM3X
    CFG_UART1INPROT_SPARTN
    CFG_UART1INPROT_UBX
    CFG_UART1OUTPROT_NMEA
    CFG_UART1OUTPROT_RTCM3X
    CFG_UART1OUTPROT_UBX
    CFG_UART2INPROT_NMEA
    CFG_UART2INPROT_RTCM3X
    CFG_UART2INPROT_SPARTN
    CFG_UART2INPROT_UBX
    CFG_UART2OUTPROT_NMEA
    CFG_UART2OUTPROT_RTCM3X
    CFG_UART2OUTPROT_UBX

**Note**: For X20P devices, UART1/UART2 parameters configure the device's physical UART ports, not the USB UART interfaces (0x050c/0x050d) which are not supported.
    CFG_USBINPROT_NMEA
    CFG_USBINPROT_RTCM3X
    CFG_USBINPROT_UBX
    CFG_USBOUTPROT_NMEA
    CFG_USBOUTPROT_RTCM3X
    CFG_USBOUTPROT_UBX

    CFG_SPARTN_USE_SOURCE

    CFG_SFIMU_IMU2ANT_LA_X
    CFG_SFIMU_IMU2ANT_LA_Y
    CFG_SFIMU_IMU2ANT_LA_Z

    CFG_SFIMU_AUTO_MNTALG_ENA
    CFG_SFIMU_IMU_MNTALG_YAW
    CFG_SFIMU_IMU_MNTALG_PITCH
    CFG_SFIMU_IMU_MNTALG_ROLL

    CFG_SFODO_COMBINE_TICKS
    CFG_SFODO_COUNT_MAX
    CFG_SFODO_DIS_AUTOCOUNTMAX
    CFG_SFODO_DIS_AUTODIRPINPOL
    CFG_SFODO_FACTOR
    CFG_SFODO_LATENCY
    CFG_SFODO_QUANT_ERROR

### Device Identification Parameters

By default, the ublox_dgnss node will search for and connect to the first device which matches the supported u-blox device families. The node automatically detects device families:

- **F9P/F9R**: Uses product ID 0x01a9 with CDC-ACM USB architecture
- **X20P**: Uses product ID 0x01ab (main interface) with CDC-ACM USB architecture
  - ⚠️ UART interfaces 0x050c/0x050d are not supported

#### Device Family Selection

The launch file passes `device_family` to the node as `DEVICE_FAMILY`. With `ros2 run`, set the uppercase node parameter directly using `--ros-args -p`.

```bash
# For F9P devices (default)
ros2 run ublox_dgnss_node ublox_dgnss_node --ros-args -p DEVICE_FAMILY:=F9P

# For F9R devices (sensor fusion capable)
ros2 run ublox_dgnss_node ublox_dgnss_node --ros-args -p DEVICE_FAMILY:=F9R

# For X20P devices (main interface 0x01ab only)
ros2 run ublox_dgnss_node ublox_dgnss_node --ros-args -p DEVICE_FAMILY:=X20P
```

#### Multi-Device Scenarios

If you have multiple devices of the same family attached simultaneously and wish to connect to a specific device, you can specify a launch parameter "DEVICE_SERIAL_STRING":

- **F9P/F9R**: Serial string should be programmed using u-center software ("CFG-USB-SERIAL_NO_STRx")
- **X20P**: Uses factory-programmed iSerial (e.g., "DBENI0OW") which is reliable and unique per device

```bash
# Connect to specific X20P device by serial
ros2 run ublox_dgnss_node ublox_dgnss_node --ros-args -p DEVICE_FAMILY:=X20P -p DEVICE_SERIAL_STRING:=DBENI0OW
```

The frame ID used in ROS 2 messages for that device can also be specified using the launch parameter "FRAME_ID".

Note: these parameters are not written to the device. They only instruct the node on how to behave.

## ROS2 UBX NAV Messages

The driver can publish the following messages. Each includes a `std_msgs/Header header`. The remaining fields match the UBX output, with names adapted to ROS IDL naming rules.

``` zsh
/ubx_esf_meas

/ubx_esf_status
/ubx_mon_comms
/ubx_nav_clock
/ubx_nav_cov
/ubx_nav_dop
/ubx_nav_eoe
/ubx_nav_hp_pos_ecef
/ubx_nav_hp_pos_llh
/ubx_nav_odo
/ubx_nav_orb
/ubx_nav_sat
/ubx_nav_sig
/ubx_nav_pos_ecef
/ubx_nav_pos_llh
/ubx_nav_pvt
/ubx_nav_rel_pos_ned
/ubx_nav_status
/ubx_nav_time_utc
/ubx_nav_vel_ecef
/ubx_nav_vel_ned
/ubx_rxm_cor
/ubx_rxm_rtcm
/ubx_rxm_measx
/ubx_rxm_rawx
/ubx_rxm_sfrbx
/ubx_rxm_spartn
/ubx_sec_sig
/ubx_sec_sig_log

```

The following topics are subscribed to

``` zsh
/ubx_esf_meas_to_device
/ntrip_client/rtcm
/ubx_rxm_pmp_to_device
/ubx_rxm_qzssl6_to_device
/ubx_rxm_spartnkey_to_device
```

Each input subscription is gated by a bool parameter; the subscription is only created
when the parameter is `true`. RTCM and ESF-MEAS default `true` (existing behaviour); the
RXM correction-input subscriptions default `false` (opt-in). The data received on each
topic is forwarded straight to the receiver over USB.

| Parameter | Default | Device family | Subscribed topic | Sends to device |
| --- | --- | --- | --- | --- |
| `RTCM_INPUT_ENABLED` | `true` | all | `/ntrip_client/rtcm` | RTCM3 correction stream (raw bytes) |
| `ESF_MEAS_INPUT_ENABLED` | `true` | **F9R** | `/ubx_esf_meas_to_device` | UBX-ESF-MEAS (sensor measurements) |
| `RXM_PMP_INPUT_ENABLED` | `false` | **X20P** | `/ubx_rxm_pmp_to_device` | UBX-RXM-PMP (L-band data from NEO-D9S) |
| `RXM_QZSSL6_INPUT_ENABLED` | `false` | **X20P** | `/ubx_rxm_qzssl6_to_device` | UBX-RXM-QZSSL6 (QZSS L6 / CLAS from NEO-D9C) |
| `RXM_SPARTNKEY_INPUT_ENABLED` | `false` | **X20P** | `/ubx_rxm_spartnkey_to_device` | UBX-RXM-SPARTNKEY (dynamic SPARTN decryption keys) |

The "device family" column restricts the subscription to that family (set via the
`DEVICE_FAMILY` parameter). Enabling a restricted input on another family logs a warning
and does not subscribe. The `/ubx_rxm_spartn` status output is likewise only published on
the X20P.

For example, to enable L-band PMP input:

``` zsh
ros2 run ublox_dgnss_node ublox_dgnss_node --ros-args -p RXM_PMP_INPUT_ENABLED:=True
```

## ROS2 NAVSATFIX Messages

In addition to the UBX NAV messages shown above, [NavSatFix messages](https://docs.ros2.org/latest/api/sensor_msgs/msg/NavSatFix.html) can also be published on the `/fix` topic.

Note that this node relies on (and hence subscribes to) three UBX NAV messages, namely `/ubx_nav_hp_pos_llh`, `/ubx_nav_cov` and `/ubx_nav_status`.

If the u-blox device is not configured to publish these three messages, the NavSatFix message will likewise not be published.

``` zsh
/fix
```

## NTRIP Client - RTCM messages

The included NTRIP client retrieves binary RTCM data from an internet-based NTRIP caster and publishes [RTCM Messages](https://index.ros.org/p/rtcm_msgs/).

An example launch file is provided. Set the values to match your NTRIP caster.

``` zsh
ros2 launch ublox_dgnss ntrip_client.launch.py use_https:=true host:=ntrip.data.gnss.ga.gov.au port:=443 mountpoint:=MBCH00AUS0 username:=username password:=password
```

The launch file also accepts the environment variables `NTRIP_USERNAME` and `NTRIP_PASSWORD` so you can keep credentials out of the launch scripts.

## Fixed Base and Rover

This package supports the use case where a fixed base station is set up to emit RTCM data and a moving rover consumes the emitted RTCM data for improved location accuracy as it moves. The base is set up to perform the survey-in procedure and, once finished, emit RTCM messages.

Example launch files are provided for this use case. Run `ublox_fb+r_base.launch.py` for the fixed base and `ublox_fb+r_rover.launch.py` for the moving rover.

## Moving Base and Rover

The ZED-F9P devices support the "moving base and rover" mode of operation, using two devices on a mobile vehicle to provide both position and orientation data.  Further information on this mode, including physical connections between the two devices and the host machine, is included in the following u-blox application note.

[ZED-F9P Moving base applications](https://www.u-blox.com/sites/default/files/documents/ZED-F9P-MovingBase_AppNote_UBX-19009093.pdf)

Note: the ZED-F9R device does not support this mode.

Example launch configuration files are included as "ublox_mb+r_base.launch.py" and "ublox_mb+r_rover.launch.py" for the base and rover devices, respectively.  The base and rover use a physical connection similar to the one described in Section 2.2.1 "Wired connection between base and rover" in the u-blox app note, with UART2 used for the wired connection between base and rover.  Both base and rover connect to the host machine via USB.  Device configuration is similar to that described in Section 2.3.2 "5 Hz navigation rate application" in the app note.

Both base and rover will output position data which can be used to publish NavSatFix messages (as described above).  The rover also outputs heading data via UBX-NAV-RELPOSNED messages.  Refer to Section 2.4 "Using the heading output" in the app note for more information.

Note: as this mode requires two ZED-F9P devices connected simultaneously, you will need to configure each device with a different serial string and specify these in the launch files. See [Device Identification Parameters](#device-identification-parameters). For X20P devices, the factory-programmed iSerial can be used directly without additional configuration.

## Helpful tips

### Did the F9 device receive and use the RTCM data?

Set `CFG_MSGOUT_UBX_RXM_RTCM_USB` to 1 in `rqt`, then run the following command to check whether the device has received and processed RTCM data.

```
ros2 topic echo /ubx_rxm_rtcm
```
If `msg_used` shows 2, then the RTCM message has been used by the device.

This [RTCM 3 Message cheat sheet](https://www.use-snip.com/kb/knowledge-base/an-rtcm-message-cheat-sheet/) can be used to determine what the `msg_type` field represents, for example, GPS, GLONASS, Galileo, SBAS, QZSS or BeiDou.

### Was a high precision location calculated?

Ensure that `CFG_MSGOUT_UBX_NAV_STATUS_USB` is set to 1. This lower-priority message reports the type of GPS fix and differential correction.

``` zsh
ros2 topic echo /ubx_nav_status
```

The output should look similar to the following example.

``` zsh
header:
  stamp:
    sec: 1684907069
    nanosec: 214298394
  frame_id: ubx
itow: 279887200
gps_fix:
  fix_type: 3
gps_fix_ok: true
diff_soln: true
wkn_set: true
tow_set: true
diff_corr: true
carr_soln_valid: true
map_matching:
  status: 0
psm:
  state: 0
spoof_det:
  state: 2
carr_soln:
  status: 0
ttff: 709
msss: 3416912
```

A `gps_fix.fix_type` of 3 indicates a 3D fix. The `diff_soln` and `diff_corr` flags indicate whether differential correction has occurred.

### How precise is my solution?

After making sure that the device is processing RTCM messages and assuming that you have launched the node with `ros2 launch ublox_dgnss ublox_rover_hpposllh.launch.py`, run the following command.

``` zsh
ros2 topic echo /ubx_nav_hp_pos_llh
```

The output should look similar to this example.

``` zsh
header:
  stamp:
    sec: 1684907675
    nanosec: 765881914
  frame_id: ubx
version: 0
invalid_lon: false
invalid_lat: false
invalid_height: false
invalid_hmsl: false
invalid_lon_hp: false
invalid_lat_hp: false
invalid_height_hp: false
invalid_hmsl_hp: false
itow: 280493800
lon: 1534256850
lat: -280021154
height: 87232
hmsl: 49963
lon_hp: 31
lat_hp: -7
height_hp: -1
hmsl_hp: 1
h_acc: 169
v_acc: 123
```

The driver puts raw UBX data in the message, so some interpretation is required.

Multiply the raw `h_acc` and `v_acc` values by 0.1 to convert them to millimeters. The example above gives `h_acc: 16.9 mm` and `v_acc: 12.3 mm`, indicating centimeter-level accuracy.

If in doubt as to what the scaling is, please look at the F9 interface description for an explanation. All debug log output is already scaled.

Use the following code as a guide to calculate high-precision longitude, latitude and height.

``` c++
// Extract the LLH and high-precision components
double lat = ubx_hppos_llh_msg->lat * 1e-7 + ubx_hppos_llh_msg->lat_hp * 1e-9;
double lon = ubx_hppos_llh_msg->lon * 1e-7 + ubx_hppos_llh_msg->lon_hp * 1e-9;
double alt = ubx_hppos_llh_msg->height * 1e-3 + ubx_hppos_llh_msg->height_hp * 1e-4;
```

-----------------------

Back to [Main Project Home](https://github.com/slgrobotics/articubot_one/wiki)

# Parts

Take a type, and give its size from the maker's drawing:

```python
from dinrail import *
from dinrail.hardware.generic import Breaker, Relay, Transformer

MAIN = Breaker("MY-BREAKER", poles=3, width=2.1, height=3.2, center=1.6)
ICE_CUBE = Relay("MY-RELAY", socket="MY-SOCKET", width=1.1, height=3.1, center=1.4)
CONTROL = Transformer("MY-TRANSFORMER", units="mm", width=80, height=110)

with BackPanel(width=18, height=14, title="My own parts") as panel:
    duct("1.5x3")
    with row():
        with dinrail():
            device("CB1", part=MAIN)
            spacer(1)
            device("CR1", part=ICE_CUBE)
            device("CR2", part=ICE_CUBE)
        device("T1", part=CONTROL)
    duct("1.5x3")

panel.save("own-parts.svg")
```

[![A breaker, two relays and a transformer with sizes of your own](images/own-parts.svg)](images/own-parts.svg)

`center` is from the top of the part down to the middle of the rail. Sizes are in inches, or in mm with `units="mm"`. You can leave out the part number until you have chosen one.

Keep your parts in a file such as `shop_parts.py`, and import them in each layout. [`automationdirect.py`](https://github.com/ssweber/dinrail/blob/main/src/dinrail/hardware/automationdirect.py) is an example.

A part can also have these:

| Option | What it is |
| --- | --- |
| `what="Safety relay"` | the words in the parts list |
| `gaps=Gaps(above=2, below=2, beside=0.5)` | the space that its maker recommends |
| `needs=Needs(above=1.5, why="battery door")` | the space that it can't do without: `above`, `below`, `left` or `right`. Nothing goes there, not even an end bracket. |
| `holes=[(0.5, 0.5), (0.5, 3.5)]`, `hole=0.2` | for a part that is screwed to the panel: its holes from its top left corner, and their diameter |
| `cutout=0.89`, `cutout=(4, 2.8)` | for a part in the door: a diameter, or a width and a height |
| `depth=3.1` | from the rail, the panel or the outside of the door |
| `socket="MY-SOCKET"` | for a plug-in relay: the part number of its socket, for the parts list |
| `cover=Cover("MY-COVER", 0.06)` | for terminals: the end cover that closes a group, and its width |
| `heat=True` | it gives off heat, so a neighbor may ask for more space |
| `look="timer"` | the look of another type. `look=""` is a plain box. |

`Gaps`, `Needs` and `Cover` come from `dinrail.hardware.generic` too.

## Types

The type picks the look, which stretches to your size. For anything else, use `OnRail`, `ScrewedDown` or `InDoor`, which are plain boxes.

### On a rail

| | Type | What it is |
| --- | --- | --- |
| ![](images/look-breaker.svg) | `Breaker` | A circuit breaker. `poles=` |
| ![](images/look-fuse.svg) | `Fuse` | A fuse holder. `poles=` |
| ![](images/look-power-supply.svg) | `PowerSupply` | A power supply |
| ![](images/look-plc.svg) | `Plc` | A PLC |
| ![](images/look-plc-card.svg) | `PlcCard` | An input or output card of a PLC |
| ![](images/look-relay.svg) | `Relay` | A relay. For an ice cube relay, give the size of its socket. |
| ![](images/look-timer.svg) | `Timer` | A timer relay |
| ![](images/look-contactor.svg) | `Contactor` | A contactor |
| ![](images/look-overload.svg) | `Overload` | An overload relay |
| ![](images/look-motor-protector.svg) | `MotorProtector` | A manual motor starter: a breaker with a knob, and the overload built in |
| ![](images/look-starter.svg) | `Starter` | A contactor with its overload, as one part |
| ![](images/look-terminal.svg) | `Terminal` | One terminal block. `count=` on the device puts several side by side. |
| ![](images/look-ethernet-switch.svg) | `EthernetSwitch` | An Ethernet switch. `ports=` |
| ![](images/look-end-bracket.svg) | `EndBracket` | An end bracket |

### Screwed to the panel

| | Type | What it is |
| --- | --- | --- |
| ![](images/look-transformer.svg) | `Transformer` | A transformer |
| ![](images/look-drive.svg) | `Drive` | A drive |
| ![](images/look-disconnect.svg) | `Disconnect` | A disconnect |
| ![](images/look-power-block.svg) | `PowerBlock` | A power distribution block. `poles=` |

### In the door

| | Type | What it is |
| --- | --- | --- |
| ![](images/look-hmi.svg) | `Hmi` | An HMI |
| ![](images/look-controller.svg) | `Controller` | A PID controller, or a panel meter |
| ![](images/look-pushbutton.svg) | `PushButton` | A pushbutton |
| ![](images/look-selector.svg) | `Selector` | A selector switch |
| ![](images/look-pilot-light.svg) | `PilotLight` | A pilot light |
| ![](images/look-lock.svg) | `Lock` | A lock or latch. Leave out `cutout=` if it comes with the enclosure. |

## Parts that dinrail knows

Use these by their number, as in `device("CB1", part="GMCB-3D-1")`.

| Part | What it is |
| --- | --- |
| `011419-00` | Thermostat |
| `781-1C-120A` | Ice cube relay, SPDT, 120 VAC |
| `781-1C-12A` | Ice cube relay, SPDT, 12 VAC |
| `781-1C-12D` | Ice cube relay, SPDT, 12 VDC |
| `781-1C-240A` | Ice cube relay, SPDT, 240 VAC |
| `781-1C-24A` | Ice cube relay, SPDT, 24 VAC |
| `781-1C-24D` | Ice cube relay, SPDT, 24 VDC |
| `781-1C-SKT` | Relay socket |
| `782-2C-120A` | Ice cube relay, DPDT, 120 VAC |
| `782-2C-12A` | Ice cube relay, DPDT, 12 VAC |
| `782-2C-12D` | Ice cube relay, DPDT, 12 VDC |
| `782-2C-240A` | Ice cube relay, DPDT, 240 VAC |
| `782-2C-24A` | Ice cube relay, DPDT, 24 VAC |
| `782-2C-24D` | Ice cube relay, DPDT, 24 VDC |
| `782-2C-SKT` | Relay socket |
| `783-3C-120A` | Ice cube relay, 3PDT, 120 VAC |
| `783-3C-12A` | Ice cube relay, 3PDT, 12 VAC |
| `783-3C-12D` | Ice cube relay, 3PDT, 12 VDC |
| `783-3C-240A` | Ice cube relay, 3PDT, 240 VAC |
| `783-3C-24A` | Ice cube relay, 3PDT, 24 VAC |
| `783-3C-24D` | Ice cube relay, 3PDT, 24 VDC |
| `783-3C-SKT` | Relay socket |
| `784-4C-120A` | Ice cube relay, 4PDT, 120 VAC |
| `784-4C-12A` | Ice cube relay, 4PDT, 12 VAC |
| `784-4C-12D` | Ice cube relay, 4PDT, 12 VDC |
| `784-4C-240A` | Ice cube relay, 4PDT, 240 VAC |
| `784-4C-24A` | Ice cube relay, 4PDT, 24 VAC |
| `784-4C-24D` | Ice cube relay, 4PDT, 24 VDC |
| `784-4C-SKT-1` | Relay socket |
| `787-1668-106-000` | Electronic circuit breaker, 8 channels |
| `BW125JAGU-3P040SB` | Molded case circuit breaker, 40 A |
| `C0-00AC` | CLICK power supply, 0.5 A |
| `C0-01AC` | CLICK power supply, 1.3 A |
| `C0-04THM` | CLICK temperature input module |
| `C0-10DD2E-D` | CLICK PLC |
| `C2-03CPU` | CLICK PLUS PLC |
| `CM5-T4W` | C-more touch screen, 4 in |
| `DN-EB35` | End bracket |
| `DN-F10MN` | Fuse holder |
| `DN-G10` | Terminal block, ground |
| `DN-Q12B-2-2-A` | Terminal block, blue |
| `DN-QG12-2-2` | Terminal block, ground |
| `DN-TL14-A` | Terminal block, 3 levels |
| `FAZ-C20/3-NA` | Circuit breaker, 3-pole, 20 A |
| `FAZ-C5/2-NA` | Circuit breaker, 2-pole, 5 A |
| `GCX1100` | Pushbutton, black, 1 NO |
| `GCX3131` | Mushroom pushbutton |
| `GCX3202-24L` | Pushbutton with a green light, 24 V, 1 NO |
| `GMCB-3D-1` | Circuit breaker, 3-pole |
| `KN-EB3` | End bracket |
| `KN-T12GRY` | Terminal block |
| `KPR-SCE-24VACDC-1` | Interface relay, 24 V |
| `MOSAIC-M1` | Safety controller |
| `MOSAIC-MOR4S8` | Safety relay module |
| `P1-15CDD2` | Digital input and output module |
| `P1-4ADL2DAL-1` | Analog input and output module |
| `P1-RX` | Remote I/O base controller |
| `PH50MLI` | Transformer |
| `PS-AMC4` | Motion controller, 4 axes |
| `PSB24-120S` | Power supply, 24 VDC |
| `PSR-24-120-3` | Power supply, 24 VDC |
| `RS4N-DE` | Relay module, 4 relays |
| `SC-E04P-24VAC` | Contactor |
| `SC-E04P-24VAC+SZ-A11T+TK26E` | Contactor, auxiliary block and overload |
| `SE2-SW5U` | Ethernet switch, 5 ports |
| `SL4848-RR-D` | SOLO temperature controller |
| `SV2A-2075+SV2-CM-MODTCP` | Servo drive with its Ethernet module |
| `ZL-RTB20` | ZIPLink terminal module |

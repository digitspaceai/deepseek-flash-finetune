# Fault codes

| Code | Meaning                       | Procedure | Part     | First step                                                            |
| ---- | ----------------------------- | --------- | -------- | --------------------------------------------------------------------- |
| E17  | Servo overload                | R4-3.2    | PN-4471  | Check the belt tension first, then the servo module.                  |
| E21  | Film tension fault            | R4-5.1    | none     | Re-thread the film past roller 3 and reset the tension arm.           |
| E33  | Low air pressure              | R2-2.4    | none     | Check the main regulator reads 6 bar before anything else.            |
| E40  | Label sensor blind            | R7-1.3    | PN-7120  | Clean the sensor lens and re-teach the label gap.                     |
| E52  | Fill nozzle drip              | R2-6.2    | PN-2203  | Close the product valve and replace the nozzle O-ring kit.            |
| E58  | Conveyor jam at the transfer  | R5-4.1    | none     | Stop the line, clear the transfer plate, check the guide rails.       |
| E64  | Printer ribbon out            | R7-2.2    | PN-7301  | Fit a new ribbon and print one test label.                            |
| E71  | Motor over-temperature        | R5-2.3    | PN-5510  | Let the motor cool for 20 minutes and replace the fan filter.         |
| E80  | Servo drive fault             | R4-7.1    | PN-4490  | Power down, wait 5 minutes, then swap the servo module.               |
| E86  | PLC backup battery low        | R1-1.4    | PN-1002  | Replace the battery with the PLC powered on, or the program is lost.  |
| E91  | Encoder error                 | R4-6.3    | PN-4415  | Check the encoder cable, then replace the encoder.                    |
| E95  | Emergency stop circuit fault  | none      | none     | Safety case: see escalation.                                          |

Which machines show which codes:

- PK-400 packer: E17, E21, E33, E71, E80, E86, E91, E95
- FL-220 filler: E33, E52, E58, E71, E86, E95
- LB-90 labeller: E40, E64, E58, E86, E95
- CV-30 conveyor: E58, E71, E91, E95

Try ISOBUS at home
Full guide: https://gunicsba.github.io/ISOBUS/try_at_home.html

1_hub.bat                 the shared "CAN bus", its status: http://127.0.0.1:30080
AgIsoVirtualTerminal      Configure > Configure CAN Hardware > Proemion CANlink, address: 127.0.0.1
                          then Control > Start/Stop
3_tractor.bat             the virtual tractor: speed, PTO, hitch

Implements, more than one can run at the same time:
2_strip_till.bat          strip-till
4_sprayer.bat             sprayer by David Balogh (screens in Hungarian only)
5_seeder.bat              seeder by David Balogh (English or Hungarian, as the terminal is set)
6_potato_planter.bat      potato planter (screens in Hungarian only), cannot plant yet: motor test, calibration, test run
7_relay_block.bat         relay block: 8 relays from the terminal or an AUX-N joystick
8_shaft_speeds.bat        combine shaft speed monitor by leompa (screens in Spanish)
11_template_machine.bat   template machine: 12 m, 4 sections, the start of your own implement

For trying the terminal:
9_iop_loader.bat          looking at screens: drop an .iop file on it; n / p next / previous, q quits. Not together with 8
10_piano.bat              tries the sounds of the terminal: a piano, alarm sounds, Christmas tunes.
                          Also plays the .mid files you copy into the samples folder
12_wolfenstein.bat        a Wolfenstein-style game, played with the soft keys of the terminal.
                          The first start is slower, while the pictures are uploaded to the terminal

Ports (all one bus): 30000 terminal, 30001 TC, 30002 strip-till, 30003 tractor,
30004 the other implements

Tractor keys: S/s faster/slower, P/p PTO up/down, H/h hitch up/down, 0 stop
Potato planter keys: m work switch, e jam, a status
Relay block keys: 1-8 input on/off (locks its relay), h relay expander fault, a status
Shaft speed monitor commands: rpm 2 0 stops shaft 2, sensor 1 fills the grain tank
Template machine keys: s simulated speed on/off (without the tractor), + / - faster/slower, w lift/lower, q quit

Show what you made: https://github.com/Open-Agriculture/AgIsoStack-plus-plus/discussions/1035

Licences and source code: licenses folder, SOURCES.txt

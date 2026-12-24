Try ISOBUS at home
Full guide: https://gunicsba.github.io/ISOBUS/otthoni_proba_en.html

1_hub.bat                 the shared "CAN bus", its status: http://127.0.0.1:30080
AgIsoVirtualTerminal      Configure > Configure CAN Hardware > Proemion CANlink, address: 127.0.0.1
                          then Control > Start/Stop
3_traktor_tractor.bat     the virtual tractor: speed, PTO, hitch

Implements, more than one can run at the same time:
2_implement_EN.bat        strip-till
4_permetezo_sprayer.bat   sprayer by David Balogh (screens in Hungarian only)
5_vetogep_seeder.bat      seeder by David Balogh (English or Hungarian, as the terminal is set)

Ports (all one bus): 30000 terminal, 30001 TC, 30002 strip-till, 30003 tractor,
30004 sprayer and seeder

Tractor keys: S/s faster/slower, P/p PTO up/down, H/h hitch up/down, 0 stop

Licences and source code: licenses folder, SOURCES.txt

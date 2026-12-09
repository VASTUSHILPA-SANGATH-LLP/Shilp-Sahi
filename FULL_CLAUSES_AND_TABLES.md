# NBC 2026 (SP 7) — Complete Verbatim Clauses & Lookup Tables for All 86 Rules

Generated directly from `data/rules/national/*.json`, `data/nbc_checker.db`, and `data/tables/*.json` (full non-truncated clause text).

---

## 1. `NBC_C4_10_2_5_2_PARAPET_THICKNESS` — Masonry parapet wall minimum thickness (>= 200 mm)
- **Clause:** `10.2.5.2` (SP 7 page `751`)
- **Parameter:** `parapet_min_thickness_m` (`m`, `data_source=model`)
- **Comparison:** `>=` `0.2`
- **Applies When:** `{"has_parapet_walls": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`10.2.5.2` (p. 751):** Parapet walls shall be at least 200 mm thick and height shall not exceed 3 times the thickness. The parapet wall shall not be thinner than the wall below. The tie-columns shall be extended into the parapet wall and terminated at the top of the parapet in a tie-beam.

## 2. `NBC_C4_10_2_5_2_PARAPET_SLENDERNESS` — Masonry parapet height-to-thickness ratio (<= 3.0)
- **Clause:** `10.2.5.2` (SP 7 page `751`)
- **Parameter:** `parapet_max_slenderness` (`ratio`, `data_source=model`)
- **Comparison:** `<=` `3.0`
- **Applies When:** `{"has_parapet_walls": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`10.2.5.2` (p. 751):** Parapet walls shall be at least 200 mm thick and height shall not exceed 3 times the thickness. The parapet wall shall not be thinner than the wall below. The tie-columns shall be extended into the parapet wall and terminated at the top of the parapet in a tie-beam.

## 3. `NBC_C4_9_1_5_2_PARAPET_MAX_HEIGHT` — Masonry parapet maximum height with top tie-beam (<= 1.20 m)
- **Clause:** `9.1.5.2` (SP 7 page `732`)
- **Parameter:** `parapet_max_height_m` (`m`, `data_source=model`)
- **Comparison:** `<=` `1.2`
- **Applies When:** `{"has_parapet_walls": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`9.1.5.2` (p. 732):** RC tie-columns and tie-beams shall extend to the top of the parapet Fig. 51. When a parapet is not confined by tie-beams, its height shall not be more than 3 times its thickness. For parapet walls with top tie-beams, the height shall not be more than 1.2 m.

## 4. `NBC_C6A_10_11_3_1_BLOCK_LENGTH_EXPANSION` — Maximum continuous covered building block length without expansion joint (<= 180 m)
- **Clause:** `10.11.3.1` (SP 7 page `884`)
- **Parameter:** `building_max_length_m` (`m`, `data_source=model`)
- **Comparison:** `<=` `180.0`
- **Applies When:** `{"max_storeys": 3}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`10.11.3.1` (p. 884):** If one bay of longitudinal bracing is provided at the centre of the building or building section, the length of the building section may be restricted to 180 m in case of covered buildings and 120 m in case of open gantries (see Fig. 3).

## 5. `NBC_C8_7_1_3_LOW_GLAZING_SAFETY_GLASS` — Safety glass (toughened/laminated) for glazing within 1.5 m above floor level
- **Clause:** `7.1.3` (SP 7 page `1426`)
- **Parameter:** `low_glazing_safety_glass` (`bool`, `data_source=input`)
- **Comparison:** `==` `1`
- **Applies When:** `{"has_low_glazing": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`7.1.3` (p. 1426):** Where any glazing is within 1.5 m above the floor level of a building, it is considered likely to be subjected to human impact and hence, shall comply with the human impact safety requirements of this Section. Safety glazing should also be used, a) where there is danger of falling infill glass material(s) from overhead glazing; b) the danger of falling due to a change in floor level; and c) in case of balustrades, stairs and floors. Based on typical accidents in glazed buildings, certain locations in buildings are found to be more vulnerable to human impact than others. Some of such critical locations are given below and shown in Fig. 19, where necessary precautions have to be followed: 1) in-and-around doors, low windows; 2) door side panels; 3) panels mistaken for a doorway or opening; 4) panels at low levels in walls and partitions; 5) bathrooms; 6) building associated with special activities, for example, gymnasia, enclosed swimming pools, etc; 7) schools and child care facilities; and 8) nursing homes and care facilities for the aged and infirmed. Suitable precautions should be taken to reduce the injuries that can result from glass breakage by, i) selecting glass of a suitable type, thickness and size; ii) enhancing a person’s awareness of presence of glass by making glass visible (manifestation of glass); and iii) minimizing manual handling of large pieces of glass during installation. Based on the above, a comprehensive suggestion on type of glass to be used at different critical location/cases is provided in Table 27 for information. [Figure: see page image] [Table: see page image] a) Broken annealed glass falling on people can cause grievous or even fatal injuries; hence it is recommended to use safety glass in locations other than defined in Case 1 where the risk of people getting hurt by falling glass is high. b) Toughened safety (tempered) glass has a safe breakage pattern, as it breaks and disintegrates into small and relatively harmless particles. However, thick toughened glass particles may stay interlocked, and fall as lumps of these multiple particles and can cause a minor or medium injury mainly due to the weight of the cluster. c) Laminated safety glass shall generally not fall out of fixing. However, where laminated glass with both glasses toughened, used for horizontal or sloped glazing, in case of failure of both toughened glasses, it may crumble as a blanket and fall out of fixing. This factor needs to be considered while designing horizontal and sloped glazing. Further, when the slope is acute, inner pane facing the floor should be laminated; and when the slope is obtuse, the outer pane facing the ground/floor should be laminated and all obtuse angle sloped glazing shall be continuously capped for safety reasons. d) Any broken glass in any glazing should be removed immediately on breakage. e) Strength of the glazing system should be such that it has the ability to hold glass in place and prevent it from falling out as a whole. f) For over-head applications like skylights and canopies, for the safety of maintenance workers and people underneath, the broken laminated glass shall be capable of sustaining a load of 100 kg for a minimum duration 30 min. 7 In case of external laminated glass facades, openable portions have to be left at regular distances for firefighting and smoke exhaust. This portion should be of toughened (safety tempered) glass and clearly indicated by suitable visible marking. See also Part F ‘Fire and Life Safety’ of this NBCS. 8 If insulating glass unit (IGU) is used in situations mentioned in this Section, then one of the following shall apply: a) If IGU is installed in areas subjected to human impact on either side, then both the panes of the unit shall meet the requirements of this Section. b) In situations where access is restricted to one side of the unit, then only the accessible side should meet the requirements of this Section. 9 Awareness of presence of glass may be by making visible manifestation. 10 For specific provisions relating to smoke evacuation, Part F ‘Fire and Life Safety’ of this NBCS may be referred.
  - **`7.1.3` (p. 1208):** Structural analysis shall use methods capable of capturing action effects with sufficient accuracy. These may include classical mechanics or numerical methods such as finite element analysis, provided the model appropriately represents the actual structure.

## 6. `NBC_D5A_7_1_1_FIREMAN_LIFT_COUNT` — Minimum fireman's lift provision for buildings > 15 m height
- **Clause:** `7.1.1(k)(1)` (SP 7 page `2294`)
- **Parameter:** `firemans_lift_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `1`
- **Applies When:** `{"min_height_gt_m": 15.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`7.1.1` (p. 2294):** Following requirements over and above those specified in 6 and 8 are applicable to all lifts provided in buildings having height more than 15 m: a) All materials of construction in load bearing elements, stairways and corridors and facades shall be non-combustible. b) The interior finishing materials shall be of very low flame spread. c) Walls of the lift well enclosure for a lift or group of lifts shall have a fire rating of 2 h. The lift well shall have a vent at the top, of area not less than 0.2 m2 per lift. d) Landing doors – Lift landing doors shall be imperforate. Collapsible doors shall not be permitted. Lift landing doors shall have a minimum fire resistance rating of 1 h for integrity in accordance with accepted standard [D-5A(10)]. e) Lift car door – Lift car doors shall be imperforate. Collapsible car doors shall not be permitted. f) Telephone or other communication facilities shall be provided in the lift car and the lift main lobby. Communication system for lifts shall also be connected to the fire control room of the building, if provided. For lifts used by persons with disabilities, the facilities shall be provided in accordance with good practice [D-5A(3)]. g) Photo luminescent safety signs shall be posted and maintained on every floor at or near the lift indicating that in case of fire, occupants shall use the stairs unless instructed otherwise. The sign shall have the plan of the respective floor showing location of the stairways. The plan shall indicate the direction to and the level of refuge floors. All signs posted and maintained on every floor of buildings open to and used by the public shall comply with the requirements of accessible signage given in good practice [D- 5A(3)]. h) All lifts (fireman‘s lifts/non fireman‘s lifts) shall be provided with Phase I operation as per 7.1.1(j) (grounding operation). j) The grounding operation may be initiated by individual switches for lifts or a common switch for a group of lifts or by a signal from smoke detector/fire alarm system/BMS room of the building where available. k) Fireman‘s lift œ The fireman‘s lift is provided in a building for the purpose of aiding firemen in evacuating trapped persons in the building and to take the equipment for fighting fire to upper levels with minimum delay. Some lifts out of all the lifts shall be identified as fireman‘s lifts. The number of required fireman‘s lifts and their locations in a building will vary depending on the size, design, complexity of the building. Some considerations are as follows: 1) There shall be at least one fireman‘s lift per building; 2) If there are multiple wings in the building, there shall be at least one fireman‘s lift per wing; 3) If there are multiple banks of lifts in the building, there shall be at least one fireman‘s lift per bank of lifts; 4) If the building height is up to 600 m and it is zoned height-wise and it does not have fireman‘s lift serving every floor of the building, then there shall be at least one fireman‘s lift per zone which shall serve the main level/fire access level and shall serve all the landings in the respective zones; and 5) If the building height is more than 600 m and it does not have any single lift serving all the floors, that is, it has all lifts serving only respective zones, the fireman‘s lift shall be provided in each zone separately, serving all landings in respective zones, with a transfer landing for transferring from one zone to another. Considering all above the fireman‘s lift(s) shall be identified on the building plan by the concerned firefighting authority. This shall be respected. To be effective in firemen operation the fireman‘s lift(s) shall be identified on the building plan and duly displayed in fire command centre. The fireman‘s lift shall fulfil the following requirements: i) The fireman‘s lift may be used by the occupants in normal times; ii) The fireman‘s lift shall be provided with a fireman‘s switch. The switch shall be a two position (ON/OFF) switch fixed at the evacuation floor (normally main entrance floor) to activate fireman‘s mode. The switch shall be housed in a box with glass cover along with suitable label and fixed adjacent to the lift at the entrance level. When the switch is turned on, all landing operating panels shall become inoperative, and the lift shall operate only from car operating panel or priority control device. When the switch is off, the lift will return to normal working; iii) The fireman‘s lift shall be provided with an audio and visual signal in the car; iv) The fireman‘s lift shall have a floor area of minimum 1.43 m2. It shall have load capacity of not less than 544 kg (8 persons lift); v) The fireman‘s lift shall be provided with power operated (automatic) doors of minimum 0.8 m width; vi) The speed of the fireman‘s lift shall be 1.0 m/s or more such that it can reach the top floor from main floor/fireman access level within 1 min. In case the building is zoned, the fireman‘s lift shall operate from the lowest served landing to the topmost served landing in 1 min; vii) Reliable back up source of power supply shall be provided for all fireman‘s lifts through automatically operated change-over switch. In case of failure of normal electric supply, it shall automatically changeover over to alternate supply. The route of wiring shall be safe from fire; viii) The normal power feeders and backup power feeders shall be provided with 2 h fire resistance rated enclosures until they reach the machine room/controller; ix) Suitable arrangements such as providing slope in the floor of lift lobby shall be made at all the landings to prevent water used during firefighting from entering the lift shafts; x) For requirements of sprinkler refer 9.24.4 of accepted standard [D-5A(7)]; xi) The words ”FIREMAN LIFT‘ shall be conspicuously displayed in fluorescent paint/colour on the lift landings at each floor level; xii) Operational requirements of fireman‘s lift – The lift shall be provided with the following operational controls, Phase I and Phase II: A) Phase I: Return to evacuation floor – Shall start when the fireman‘s switch at the evacuation floor is turned to the ”ON‘ position or the signal from smoke detector/fire alarm system (if provided by the building management system) is on. All lifts controlled by this switch/signal shall cancel all existing car calls and separate from landing calls and no landing or car calls shall be registered. The audio and visual signal shall be turned on. All heat and smoke-sensitive door reopening devices shall be rendered inoperative. If the lift is travelling towards the evacuation floor, it shall continue driving to that floor. If the lift is travelling away from the evacuation floor, it shall reverse its direction at the nearest possible floor without opening its doors and return non-stop to the evacuation floor. If the lift is standing at a floor other than the evacuation floor, it shall close the doors and start travelling non-stop to the evacuation floor. When at the evacuation floor the lift shall park with doors open. The continuous audio signal is turned off after this return drive. The visual signal shall remain activated until the lift is restored to normal operation. NOTE – If the building is designed for alternative evacuation floor, in case of fire at main floor the lifts shall park at the alternative evacuation floor with doors open. B) Phase II: Operation of the lift – The Phase II is started after Phase I, if the fireman‘s switch is ”ON‘. If the lifts are grounded by the signal from smoke detector/fire alarm system, for Phase II to begin it shall be necessary to turn the fireman‘s switch ”ON‘. The lift does not respond to landing calls but registers car calls. All heat and smoke sensitive door reopening devices are rendered inoperative. When the car call button is pressed the doors start closing. If the button is released before the doors are fully closed, they re-open. The car call is registered only when the doors are fully closed. After registering a car call the lift starts driving to the call. If more than one car call is registered, only the nearest call is answered, and the remaining calls will be cancelled at the first stop. At the floor the doors are opened by pushing the door open button. If the button is released before the doors are fully open, they re-close. The lift returns to normal service when it stands at the evacuation floor with doors open and the switch is turned ”OFF‘ thereafter. The operation of fireman‘s lift shall be by means of a full set of push buttons in the car. Other operating systems shall be rendered inoperative.
  - **`7.1.1` (p. 2452):** The safety doors shall have mechanical strength in the closed position, capable of withstanding a force of 300 N applied at any point perpendicular to the door surface on either side, evenly distributed over an area of 500 mm2. This force should not cause permanent deformation of the door or impair its normal function. The height of the safety doors shall be considered as 2.0 m unless restricted by a car height of less than 2.0 m. This requirement does not apply to emergency access doors for automatic systems. The size of the emergency access doors may be restricted to 0.65 m in width and 2.0 m in height. If the main door(s) is intended to be closed manually by the user, the control devices shall be located such that the door is visible from the operating position. Safety devices shall not be easily accessible to users. The safety device preventing the door from opening shall be designed as an interlock. The movement of the load-carrying means shall not be possible until the locking device(s) has/have engaged by at least 7 mm. The latch shall resist without permanent deformation or release of the latch when a force of 1 000 N is applied at the height of the latch in the direction of the door opening. The latch shall remain engaged and held permanently in position. Electromagnets, pneumatic and hydraulic devices shall not be used as retainers.

## 7. `NBC_D5A_7_1_1_FIREMAN_LIFT_AREA_15_60` — Fireman's lift minimum car floor area (>= 1.43 sqm for 15-60 m height)
- **Clause:** `7.1.1(k)(iv)` (SP 7 page `2295`)
- **Parameter:** `firemans_lift_area_sqm` (`sqm`, `data_source=input`)
- **Comparison:** `>=` `1.43`
- **Applies When:** `{"min_height_gt_m": 15.0, "max_height_m": 60.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`7.1.1` (p. 2294):** Following requirements over and above those specified in 6 and 8 are applicable to all lifts provided in buildings having height more than 15 m: a) All materials of construction in load bearing elements, stairways and corridors and facades shall be non-combustible. b) The interior finishing materials shall be of very low flame spread. c) Walls of the lift well enclosure for a lift or group of lifts shall have a fire rating of 2 h. The lift well shall have a vent at the top, of area not less than 0.2 m2 per lift. d) Landing doors – Lift landing doors shall be imperforate. Collapsible doors shall not be permitted. Lift landing doors shall have a minimum fire resistance rating of 1 h for integrity in accordance with accepted standard [D-5A(10)]. e) Lift car door – Lift car doors shall be imperforate. Collapsible car doors shall not be permitted. f) Telephone or other communication facilities shall be provided in the lift car and the lift main lobby. Communication system for lifts shall also be connected to the fire control room of the building, if provided. For lifts used by persons with disabilities, the facilities shall be provided in accordance with good practice [D-5A(3)]. g) Photo luminescent safety signs shall be posted and maintained on every floor at or near the lift indicating that in case of fire, occupants shall use the stairs unless instructed otherwise. The sign shall have the plan of the respective floor showing location of the stairways. The plan shall indicate the direction to and the level of refuge floors. All signs posted and maintained on every floor of buildings open to and used by the public shall comply with the requirements of accessible signage given in good practice [D- 5A(3)]. h) All lifts (fireman‘s lifts/non fireman‘s lifts) shall be provided with Phase I operation as per 7.1.1(j) (grounding operation). j) The grounding operation may be initiated by individual switches for lifts or a common switch for a group of lifts or by a signal from smoke detector/fire alarm system/BMS room of the building where available. k) Fireman‘s lift œ The fireman‘s lift is provided in a building for the purpose of aiding firemen in evacuating trapped persons in the building and to take the equipment for fighting fire to upper levels with minimum delay. Some lifts out of all the lifts shall be identified as fireman‘s lifts. The number of required fireman‘s lifts and their locations in a building will vary depending on the size, design, complexity of the building. Some considerations are as follows: 1) There shall be at least one fireman‘s lift per building; 2) If there are multiple wings in the building, there shall be at least one fireman‘s lift per wing; 3) If there are multiple banks of lifts in the building, there shall be at least one fireman‘s lift per bank of lifts; 4) If the building height is up to 600 m and it is zoned height-wise and it does not have fireman‘s lift serving every floor of the building, then there shall be at least one fireman‘s lift per zone which shall serve the main level/fire access level and shall serve all the landings in the respective zones; and 5) If the building height is more than 600 m and it does not have any single lift serving all the floors, that is, it has all lifts serving only respective zones, the fireman‘s lift shall be provided in each zone separately, serving all landings in respective zones, with a transfer landing for transferring from one zone to another. Considering all above the fireman‘s lift(s) shall be identified on the building plan by the concerned firefighting authority. This shall be respected. To be effective in firemen operation the fireman‘s lift(s) shall be identified on the building plan and duly displayed in fire command centre. The fireman‘s lift shall fulfil the following requirements: i) The fireman‘s lift may be used by the occupants in normal times; ii) The fireman‘s lift shall be provided with a fireman‘s switch. The switch shall be a two position (ON/OFF) switch fixed at the evacuation floor (normally main entrance floor) to activate fireman‘s mode. The switch shall be housed in a box with glass cover along with suitable label and fixed adjacent to the lift at the entrance level. When the switch is turned on, all landing operating panels shall become inoperative, and the lift shall operate only from car operating panel or priority control device. When the switch is off, the lift will return to normal working; iii) The fireman‘s lift shall be provided with an audio and visual signal in the car; iv) The fireman‘s lift shall have a floor area of minimum 1.43 m2. It shall have load capacity of not less than 544 kg (8 persons lift); v) The fireman‘s lift shall be provided with power operated (automatic) doors of minimum 0.8 m width; vi) The speed of the fireman‘s lift shall be 1.0 m/s or more such that it can reach the top floor from main floor/fireman access level within 1 min. In case the building is zoned, the fireman‘s lift shall operate from the lowest served landing to the topmost served landing in 1 min; vii) Reliable back up source of power supply shall be provided for all fireman‘s lifts through automatically operated change-over switch. In case of failure of normal electric supply, it shall automatically changeover over to alternate supply. The route of wiring shall be safe from fire; viii) The normal power feeders and backup power feeders shall be provided with 2 h fire resistance rated enclosures until they reach the machine room/controller; ix) Suitable arrangements such as providing slope in the floor of lift lobby shall be made at all the landings to prevent water used during firefighting from entering the lift shafts; x) For requirements of sprinkler refer 9.24.4 of accepted standard [D-5A(7)]; xi) The words ”FIREMAN LIFT‘ shall be conspicuously displayed in fluorescent paint/colour on the lift landings at each floor level; xii) Operational requirements of fireman‘s lift – The lift shall be provided with the following operational controls, Phase I and Phase II: A) Phase I: Return to evacuation floor – Shall start when the fireman‘s switch at the evacuation floor is turned to the ”ON‘ position or the signal from smoke detector/fire alarm system (if provided by the building management system) is on. All lifts controlled by this switch/signal shall cancel all existing car calls and separate from landing calls and no landing or car calls shall be registered. The audio and visual signal shall be turned on. All heat and smoke-sensitive door reopening devices shall be rendered inoperative. If the lift is travelling towards the evacuation floor, it shall continue driving to that floor. If the lift is travelling away from the evacuation floor, it shall reverse its direction at the nearest possible floor without opening its doors and return non-stop to the evacuation floor. If the lift is standing at a floor other than the evacuation floor, it shall close the doors and start travelling non-stop to the evacuation floor. When at the evacuation floor the lift shall park with doors open. The continuous audio signal is turned off after this return drive. The visual signal shall remain activated until the lift is restored to normal operation. NOTE – If the building is designed for alternative evacuation floor, in case of fire at main floor the lifts shall park at the alternative evacuation floor with doors open. B) Phase II: Operation of the lift – The Phase II is started after Phase I, if the fireman‘s switch is ”ON‘. If the lifts are grounded by the signal from smoke detector/fire alarm system, for Phase II to begin it shall be necessary to turn the fireman‘s switch ”ON‘. The lift does not respond to landing calls but registers car calls. All heat and smoke sensitive door reopening devices are rendered inoperative. When the car call button is pressed the doors start closing. If the button is released before the doors are fully closed, they re-open. The car call is registered only when the doors are fully closed. After registering a car call the lift starts driving to the call. If more than one car call is registered, only the nearest call is answered, and the remaining calls will be cancelled at the first stop. At the floor the doors are opened by pushing the door open button. If the button is released before the doors are fully open, they re-close. The lift returns to normal service when it stands at the evacuation floor with doors open and the switch is turned ”OFF‘ thereafter. The operation of fireman‘s lift shall be by means of a full set of push buttons in the car. Other operating systems shall be rendered inoperative.
  - **`7.1.1` (p. 2452):** The safety doors shall have mechanical strength in the closed position, capable of withstanding a force of 300 N applied at any point perpendicular to the door surface on either side, evenly distributed over an area of 500 mm2. This force should not cause permanent deformation of the door or impair its normal function. The height of the safety doors shall be considered as 2.0 m unless restricted by a car height of less than 2.0 m. This requirement does not apply to emergency access doors for automatic systems. The size of the emergency access doors may be restricted to 0.65 m in width and 2.0 m in height. If the main door(s) is intended to be closed manually by the user, the control devices shall be located such that the door is visible from the operating position. Safety devices shall not be easily accessible to users. The safety device preventing the door from opening shall be designed as an interlock. The movement of the load-carrying means shall not be possible until the locking device(s) has/have engaged by at least 7 mm. The latch shall resist without permanent deformation or release of the latch when a force of 1 000 N is applied at the height of the latch in the direction of the door opening. The latch shall remain engaged and held permanently in position. Electromagnets, pneumatic and hydraulic devices shall not be used as retainers.

## 8. `NBC_D5A_7_1_2_FIREMAN_LIFT_AREA_OVER_60` — Fireman's lift minimum car floor area (>= 2.35 sqm for > 60 m height)
- **Clause:** `7.1.2(a)(1)` (SP 7 page `2296`)
- **Parameter:** `firemans_lift_area_sqm` (`sqm`, `data_source=input`)
- **Comparison:** `>=` `2.35`
- **Applies When:** `{"min_height_gt_m": 60.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`7.1.2` (p. 2296):** The following requirements over and above those specified in 7.1.1 are applicable to the lifts and lift enclosures provided in buildings having height more than 60 m: a) Fireman‘s lifts — Following additional requirements apply to all fireman‘s lifts in the building: 1) The fireman‘s lift shall have loading capacity of not less than 1 000 kg and floor area not less than 2.35 m2; 2) Electrical equipment within the fireman‘s lift well and on the car, located within 1.0 m of any wall containing a landing door, shall be protected from dripping and splashing water or provided with enclosures classified to at least IPX3 according to good practice [D-5A(11)]; 3) The electrical switchgear placed less than 1 m above lift pit floor shall be protected to IP67 according to good practice [D-5A(11)]. The socket outlet and lowest lamp shall also be located at least 0.5 m above the highest permissible water level in the pit; 4) Suitable means shall be provided in the lift pit to ensure that water will not rise above the level of the fully compressed car buffer; 5) Means shall be provided to prevent the water level in the pit from reaching equipment which could create a malfunction of the fireman‘s lift; and 6) Alternative source of power supply shall be provided for all fireman‘s lifts through automatically operated changeover switch. In case of failure of normal electric supply, it shall automatically change over to alternative supply. The route of wiring shall be safe from fire. b) There shall be fire command centre (FCC) and/or building management system (BMS) room in the building. CCTV cameras shall be fixed in the lift lobbies and the display screen(s) shall be placed in the FCC or BMS room.
  - **`7.1.2` (p. 1940):** Based upon ease of operation, geographical constraints, safety, and applications, there are two kinds of distribution networks underground pre-insulated and above-ground site insulated chilled water distribution systems. Carbon steel or mild steel pipes should be used for chilled water and condenser water distribution piping, with proper protective coating wrap for preventing thermal losses. In the Indian context, an indicative DC system design (including the distribution system) is presented in Fig. 2. However, the actual design specifications may vary depending on a multitude of factors. Distribution pipelines should be designed with a life expectancy of minimum 40 years. Following shall be the default design conditions for the distribution network, unless specified by the designer/user: a) Ambient temperature (for design): based on where the DC system is located; b) Chilled water supply temperature at DCP: 5 ºC ± 1 ºC; c) Temperature rise in the chilled water supply distribution network: 0.5 ºC to1 ºC per unit length (0.5 ºC up to 5 000 m); d) Approach across Energy Transfer Station: </= 1.1 ºC; e) Chilled water supply temperature at consumer end: 6 ºC ± 1 ºC; f) Chilled water return temperature at consumer end: 15 ºC ± 1 ºC; g) Temperature drop in the chilled water return distribution network: 0.5 ºC to 1 ºC; h) Chilled water return temperature at DCP: 14 ºC ± 1 ºC; and j) Design pressure of the chilled water distribution network: 5 bar to 15 bar (g) (depends on the overall DCS design and building elevation).

## 9. `NBC_D5A_7_1_1_FIREMAN_LIFT_DOOR_WIDTH` — Fireman's lift minimum power-operated door clear width (>= 0.80 m)
- **Clause:** `7.1.1(k)(v)` (SP 7 page `2295`)
- **Parameter:** `firemans_lift_door_width_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `0.8`
- **Applies When:** `{"min_height_gt_m": 15.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`7.1.1` (p. 2294):** Following requirements over and above those specified in 6 and 8 are applicable to all lifts provided in buildings having height more than 15 m: a) All materials of construction in load bearing elements, stairways and corridors and facades shall be non-combustible. b) The interior finishing materials shall be of very low flame spread. c) Walls of the lift well enclosure for a lift or group of lifts shall have a fire rating of 2 h. The lift well shall have a vent at the top, of area not less than 0.2 m2 per lift. d) Landing doors – Lift landing doors shall be imperforate. Collapsible doors shall not be permitted. Lift landing doors shall have a minimum fire resistance rating of 1 h for integrity in accordance with accepted standard [D-5A(10)]. e) Lift car door – Lift car doors shall be imperforate. Collapsible car doors shall not be permitted. f) Telephone or other communication facilities shall be provided in the lift car and the lift main lobby. Communication system for lifts shall also be connected to the fire control room of the building, if provided. For lifts used by persons with disabilities, the facilities shall be provided in accordance with good practice [D-5A(3)]. g) Photo luminescent safety signs shall be posted and maintained on every floor at or near the lift indicating that in case of fire, occupants shall use the stairs unless instructed otherwise. The sign shall have the plan of the respective floor showing location of the stairways. The plan shall indicate the direction to and the level of refuge floors. All signs posted and maintained on every floor of buildings open to and used by the public shall comply with the requirements of accessible signage given in good practice [D- 5A(3)]. h) All lifts (fireman‘s lifts/non fireman‘s lifts) shall be provided with Phase I operation as per 7.1.1(j) (grounding operation). j) The grounding operation may be initiated by individual switches for lifts or a common switch for a group of lifts or by a signal from smoke detector/fire alarm system/BMS room of the building where available. k) Fireman‘s lift œ The fireman‘s lift is provided in a building for the purpose of aiding firemen in evacuating trapped persons in the building and to take the equipment for fighting fire to upper levels with minimum delay. Some lifts out of all the lifts shall be identified as fireman‘s lifts. The number of required fireman‘s lifts and their locations in a building will vary depending on the size, design, complexity of the building. Some considerations are as follows: 1) There shall be at least one fireman‘s lift per building; 2) If there are multiple wings in the building, there shall be at least one fireman‘s lift per wing; 3) If there are multiple banks of lifts in the building, there shall be at least one fireman‘s lift per bank of lifts; 4) If the building height is up to 600 m and it is zoned height-wise and it does not have fireman‘s lift serving every floor of the building, then there shall be at least one fireman‘s lift per zone which shall serve the main level/fire access level and shall serve all the landings in the respective zones; and 5) If the building height is more than 600 m and it does not have any single lift serving all the floors, that is, it has all lifts serving only respective zones, the fireman‘s lift shall be provided in each zone separately, serving all landings in respective zones, with a transfer landing for transferring from one zone to another. Considering all above the fireman‘s lift(s) shall be identified on the building plan by the concerned firefighting authority. This shall be respected. To be effective in firemen operation the fireman‘s lift(s) shall be identified on the building plan and duly displayed in fire command centre. The fireman‘s lift shall fulfil the following requirements: i) The fireman‘s lift may be used by the occupants in normal times; ii) The fireman‘s lift shall be provided with a fireman‘s switch. The switch shall be a two position (ON/OFF) switch fixed at the evacuation floor (normally main entrance floor) to activate fireman‘s mode. The switch shall be housed in a box with glass cover along with suitable label and fixed adjacent to the lift at the entrance level. When the switch is turned on, all landing operating panels shall become inoperative, and the lift shall operate only from car operating panel or priority control device. When the switch is off, the lift will return to normal working; iii) The fireman‘s lift shall be provided with an audio and visual signal in the car; iv) The fireman‘s lift shall have a floor area of minimum 1.43 m2. It shall have load capacity of not less than 544 kg (8 persons lift); v) The fireman‘s lift shall be provided with power operated (automatic) doors of minimum 0.8 m width; vi) The speed of the fireman‘s lift shall be 1.0 m/s or more such that it can reach the top floor from main floor/fireman access level within 1 min. In case the building is zoned, the fireman‘s lift shall operate from the lowest served landing to the topmost served landing in 1 min; vii) Reliable back up source of power supply shall be provided for all fireman‘s lifts through automatically operated change-over switch. In case of failure of normal electric supply, it shall automatically changeover over to alternate supply. The route of wiring shall be safe from fire; viii) The normal power feeders and backup power feeders shall be provided with 2 h fire resistance rated enclosures until they reach the machine room/controller; ix) Suitable arrangements such as providing slope in the floor of lift lobby shall be made at all the landings to prevent water used during firefighting from entering the lift shafts; x) For requirements of sprinkler refer 9.24.4 of accepted standard [D-5A(7)]; xi) The words ”FIREMAN LIFT‘ shall be conspicuously displayed in fluorescent paint/colour on the lift landings at each floor level; xii) Operational requirements of fireman‘s lift – The lift shall be provided with the following operational controls, Phase I and Phase II: A) Phase I: Return to evacuation floor – Shall start when the fireman‘s switch at the evacuation floor is turned to the ”ON‘ position or the signal from smoke detector/fire alarm system (if provided by the building management system) is on. All lifts controlled by this switch/signal shall cancel all existing car calls and separate from landing calls and no landing or car calls shall be registered. The audio and visual signal shall be turned on. All heat and smoke-sensitive door reopening devices shall be rendered inoperative. If the lift is travelling towards the evacuation floor, it shall continue driving to that floor. If the lift is travelling away from the evacuation floor, it shall reverse its direction at the nearest possible floor without opening its doors and return non-stop to the evacuation floor. If the lift is standing at a floor other than the evacuation floor, it shall close the doors and start travelling non-stop to the evacuation floor. When at the evacuation floor the lift shall park with doors open. The continuous audio signal is turned off after this return drive. The visual signal shall remain activated until the lift is restored to normal operation. NOTE – If the building is designed for alternative evacuation floor, in case of fire at main floor the lifts shall park at the alternative evacuation floor with doors open. B) Phase II: Operation of the lift – The Phase II is started after Phase I, if the fireman‘s switch is ”ON‘. If the lifts are grounded by the signal from smoke detector/fire alarm system, for Phase II to begin it shall be necessary to turn the fireman‘s switch ”ON‘. The lift does not respond to landing calls but registers car calls. All heat and smoke sensitive door reopening devices are rendered inoperative. When the car call button is pressed the doors start closing. If the button is released before the doors are fully closed, they re-open. The car call is registered only when the doors are fully closed. After registering a car call the lift starts driving to the call. If more than one car call is registered, only the nearest call is answered, and the remaining calls will be cancelled at the first stop. At the floor the doors are opened by pushing the door open button. If the button is released before the doors are fully open, they re-close. The lift returns to normal service when it stands at the evacuation floor with doors open and the switch is turned ”OFF‘ thereafter. The operation of fireman‘s lift shall be by means of a full set of push buttons in the car. Other operating systems shall be rendered inoperative.
  - **`7.1.1` (p. 2452):** The safety doors shall have mechanical strength in the closed position, capable of withstanding a force of 300 N applied at any point perpendicular to the door surface on either side, evenly distributed over an area of 500 mm2. This force should not cause permanent deformation of the door or impair its normal function. The height of the safety doors shall be considered as 2.0 m unless restricted by a car height of less than 2.0 m. This requirement does not apply to emergency access doors for automatic systems. The size of the emergency access doors may be restricted to 0.65 m in width and 2.0 m in height. If the main door(s) is intended to be closed manually by the user, the control devices shall be located such that the door is visible from the operating position. Safety devices shall not be easily accessible to users. The safety device preventing the door from opening shall be designed as an interlock. The movement of the load-carrying means shall not be possible until the locking device(s) has/have engaged by at least 7 mm. The latch shall resist without permanent deformation or release of the latch when a force of 1 000 N is applied at the height of the latch in the direction of the door opening. The latch shall remain engaged and held permanently in position. Electromagnets, pneumatic and hydraulic devices shall not be used as retainers.

## 10. `NBC_D5A_7_1_1_LIFT_WELL_FIRE_RATING` — Lift well enclosure minimum fire resistance rating (>= 120 min)
- **Clause:** `7.1.1(c)` (SP 7 page `2294`)
- **Parameter:** `lift_well_fire_rating_min` (`min`, `data_source=input`)
- **Comparison:** `>=` `120`
- **Applies When:** `{"min_height_gt_m": 15.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`7.1.1` (p. 2294):** Following requirements over and above those specified in 6 and 8 are applicable to all lifts provided in buildings having height more than 15 m: a) All materials of construction in load bearing elements, stairways and corridors and facades shall be non-combustible. b) The interior finishing materials shall be of very low flame spread. c) Walls of the lift well enclosure for a lift or group of lifts shall have a fire rating of 2 h. The lift well shall have a vent at the top, of area not less than 0.2 m2 per lift. d) Landing doors – Lift landing doors shall be imperforate. Collapsible doors shall not be permitted. Lift landing doors shall have a minimum fire resistance rating of 1 h for integrity in accordance with accepted standard [D-5A(10)]. e) Lift car door – Lift car doors shall be imperforate. Collapsible car doors shall not be permitted. f) Telephone or other communication facilities shall be provided in the lift car and the lift main lobby. Communication system for lifts shall also be connected to the fire control room of the building, if provided. For lifts used by persons with disabilities, the facilities shall be provided in accordance with good practice [D-5A(3)]. g) Photo luminescent safety signs shall be posted and maintained on every floor at or near the lift indicating that in case of fire, occupants shall use the stairs unless instructed otherwise. The sign shall have the plan of the respective floor showing location of the stairways. The plan shall indicate the direction to and the level of refuge floors. All signs posted and maintained on every floor of buildings open to and used by the public shall comply with the requirements of accessible signage given in good practice [D- 5A(3)]. h) All lifts (fireman‘s lifts/non fireman‘s lifts) shall be provided with Phase I operation as per 7.1.1(j) (grounding operation). j) The grounding operation may be initiated by individual switches for lifts or a common switch for a group of lifts or by a signal from smoke detector/fire alarm system/BMS room of the building where available. k) Fireman‘s lift œ The fireman‘s lift is provided in a building for the purpose of aiding firemen in evacuating trapped persons in the building and to take the equipment for fighting fire to upper levels with minimum delay. Some lifts out of all the lifts shall be identified as fireman‘s lifts. The number of required fireman‘s lifts and their locations in a building will vary depending on the size, design, complexity of the building. Some considerations are as follows: 1) There shall be at least one fireman‘s lift per building; 2) If there are multiple wings in the building, there shall be at least one fireman‘s lift per wing; 3) If there are multiple banks of lifts in the building, there shall be at least one fireman‘s lift per bank of lifts; 4) If the building height is up to 600 m and it is zoned height-wise and it does not have fireman‘s lift serving every floor of the building, then there shall be at least one fireman‘s lift per zone which shall serve the main level/fire access level and shall serve all the landings in the respective zones; and 5) If the building height is more than 600 m and it does not have any single lift serving all the floors, that is, it has all lifts serving only respective zones, the fireman‘s lift shall be provided in each zone separately, serving all landings in respective zones, with a transfer landing for transferring from one zone to another. Considering all above the fireman‘s lift(s) shall be identified on the building plan by the concerned firefighting authority. This shall be respected. To be effective in firemen operation the fireman‘s lift(s) shall be identified on the building plan and duly displayed in fire command centre. The fireman‘s lift shall fulfil the following requirements: i) The fireman‘s lift may be used by the occupants in normal times; ii) The fireman‘s lift shall be provided with a fireman‘s switch. The switch shall be a two position (ON/OFF) switch fixed at the evacuation floor (normally main entrance floor) to activate fireman‘s mode. The switch shall be housed in a box with glass cover along with suitable label and fixed adjacent to the lift at the entrance level. When the switch is turned on, all landing operating panels shall become inoperative, and the lift shall operate only from car operating panel or priority control device. When the switch is off, the lift will return to normal working; iii) The fireman‘s lift shall be provided with an audio and visual signal in the car; iv) The fireman‘s lift shall have a floor area of minimum 1.43 m2. It shall have load capacity of not less than 544 kg (8 persons lift); v) The fireman‘s lift shall be provided with power operated (automatic) doors of minimum 0.8 m width; vi) The speed of the fireman‘s lift shall be 1.0 m/s or more such that it can reach the top floor from main floor/fireman access level within 1 min. In case the building is zoned, the fireman‘s lift shall operate from the lowest served landing to the topmost served landing in 1 min; vii) Reliable back up source of power supply shall be provided for all fireman‘s lifts through automatically operated change-over switch. In case of failure of normal electric supply, it shall automatically changeover over to alternate supply. The route of wiring shall be safe from fire; viii) The normal power feeders and backup power feeders shall be provided with 2 h fire resistance rated enclosures until they reach the machine room/controller; ix) Suitable arrangements such as providing slope in the floor of lift lobby shall be made at all the landings to prevent water used during firefighting from entering the lift shafts; x) For requirements of sprinkler refer 9.24.4 of accepted standard [D-5A(7)]; xi) The words ”FIREMAN LIFT‘ shall be conspicuously displayed in fluorescent paint/colour on the lift landings at each floor level; xii) Operational requirements of fireman‘s lift – The lift shall be provided with the following operational controls, Phase I and Phase II: A) Phase I: Return to evacuation floor – Shall start when the fireman‘s switch at the evacuation floor is turned to the ”ON‘ position or the signal from smoke detector/fire alarm system (if provided by the building management system) is on. All lifts controlled by this switch/signal shall cancel all existing car calls and separate from landing calls and no landing or car calls shall be registered. The audio and visual signal shall be turned on. All heat and smoke-sensitive door reopening devices shall be rendered inoperative. If the lift is travelling towards the evacuation floor, it shall continue driving to that floor. If the lift is travelling away from the evacuation floor, it shall reverse its direction at the nearest possible floor without opening its doors and return non-stop to the evacuation floor. If the lift is standing at a floor other than the evacuation floor, it shall close the doors and start travelling non-stop to the evacuation floor. When at the evacuation floor the lift shall park with doors open. The continuous audio signal is turned off after this return drive. The visual signal shall remain activated until the lift is restored to normal operation. NOTE – If the building is designed for alternative evacuation floor, in case of fire at main floor the lifts shall park at the alternative evacuation floor with doors open. B) Phase II: Operation of the lift – The Phase II is started after Phase I, if the fireman‘s switch is ”ON‘. If the lifts are grounded by the signal from smoke detector/fire alarm system, for Phase II to begin it shall be necessary to turn the fireman‘s switch ”ON‘. The lift does not respond to landing calls but registers car calls. All heat and smoke sensitive door reopening devices are rendered inoperative. When the car call button is pressed the doors start closing. If the button is released before the doors are fully closed, they re-open. The car call is registered only when the doors are fully closed. After registering a car call the lift starts driving to the call. If more than one car call is registered, only the nearest call is answered, and the remaining calls will be cancelled at the first stop. At the floor the doors are opened by pushing the door open button. If the button is released before the doors are fully open, they re-close. The lift returns to normal service when it stands at the evacuation floor with doors open and the switch is turned ”OFF‘ thereafter. The operation of fireman‘s lift shall be by means of a full set of push buttons in the car. Other operating systems shall be rendered inoperative.
  - **`7.1.1` (p. 2452):** The safety doors shall have mechanical strength in the closed position, capable of withstanding a force of 300 N applied at any point perpendicular to the door surface on either side, evenly distributed over an area of 500 mm2. This force should not cause permanent deformation of the door or impair its normal function. The height of the safety doors shall be considered as 2.0 m unless restricted by a car height of less than 2.0 m. This requirement does not apply to emergency access doors for automatic systems. The size of the emergency access doors may be restricted to 0.65 m in width and 2.0 m in height. If the main door(s) is intended to be closed manually by the user, the control devices shall be located such that the door is visible from the operating position. Safety devices shall not be easily accessible to users. The safety device preventing the door from opening shall be designed as an interlock. The movement of the load-carrying means shall not be possible until the locking device(s) has/have engaged by at least 7 mm. The latch shall resist without permanent deformation or release of the latch when a force of 1 000 N is applied at the height of the latch in the direction of the door opening. The latch shall remain engaged and held permanently in position. Electromagnets, pneumatic and hydraulic devices shall not be used as retainers.

## 11. `NBC_D5B_6_1_1_ESCALATOR_HEADROOM` — Escalator / moving walk minimum clear height above steps (>= 2.30 m)
- **Clause:** `6.1.1` (SP 7 page `2378`)
- **Parameter:** `escalator_clear_height_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `2.3`
- **Applies When:** `{"has_escalator": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`6.1.1` (p. 2378):** The clear height above the steps of the escalator or pallets or belt of the moving walk at all points shall not be less than 2.30 m (see X4 in Fig. 5 and Fig. 7). The clear height shall extend to the end of the newel. NOTE — The clear height of 2.30 m should also be applied to the unrestricted area.

## 12. `NBC_D5B_8_3_ESCALATOR_STEP_WIDTH` — Escalator nominal step width range (0.58 m to 1.10 m)
- **Clause:** `8.3` (SP 7 page `2390`)
- **Parameter:** `escalator_step_width_m` (`m`, `data_source=input`)
- **Comparison:** `between` `[0.58, 1.1]`
- **Applies When:** `{"has_escalator": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`8.3` (p. 2390):** For escalators and moving walks, the nominal width shall not be less than 0.58 m and not exceed 1.10 m. For moving walks with an angle of inclination up to 6°, widths up to 1.65 m are permitted.

## 13. `NBC_D1_4_2_8_4_DAYLIGHT_ROOM_DEPTH` — Unilateral daylighting room depth-to-window-head-height ratio (<= 2.5)
- **Clause:** `4.2.8.4` (SP 7 page `1573`)
- **Parameter:** `unilateral_daylight_depth_ratio` (`ratio`, `data_source=input`)
- **Comparison:** `<=` `2.5`
- **Applies When:** `{"has_rooms": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.8.4` (p. 1573):** Unilateral lighting from side openings will, in general, be unsatisfactory if the effective width of the room is more than 2 to 2.5 times the distance from the floor to the top of the opening. In such cases provision of light shelves is always advantageous.

## 14. `NBC_D1_4_2_8_5_WIDE_ROOM_DUAL_OPENINGS` — Rooms >= 7.0 m wide provided with daylight openings on two opposite sides
- **Clause:** `4.2.8.5` (SP 7 page `1573`)
- **Parameter:** `wide_room_dual_side_openings` (`bool`, `data_source=input`)
- **Comparison:** `==` `1`
- **Applies When:** `{"has_wide_room_7m": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.8.5` (p. 1573):** Openings on two opposite sides will give greater uniformity of internal daylight illumination, especially when the room is 7 m or more across. They also minimize glare by illuminating the wall surrounding each of the opposing openings. Side openings on one side and clerestory openings on the opposite side may be provided where the situation so requires.

## 15. `NBC_D5A_5_2_LIFT_LOBBY_MIN_DEPTH_RATIO` — Dual-line lift lobby depth (>= 1.5x lift car depth)
- **Clause:** `5.2` (SP 7 page `2237`)
- **Parameter:** `lift_lobby_depth_ratio` (`ratio`, `data_source=input`)
- **Comparison:** `>=` `1.5`
- **Applies When:** `{"min_height_gt_m": 15.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`5.2` (p. 2237):** The lift lobby should be designed appropriately since this has bearing on the traffic handling especially when more number of lifts are involved. In a dual line arrangement (lifts opposite to each other) the lobby should be between 1.5 times and 2.5 times the depth of one car. Typically, the greater the number of lifts, the bigger the multiplier to be used. As an example, a quadruplex may use 1.5 to 2, where as an octuplet will need 2 to 2.5. For in-line (single line) arrangements, the lobby can be typically half of the above recommendations.

## 16. `NBC_D5A_5_6_1_MAX_LIFTS_STRAIGHT_LINE` — Maximum passenger lifts in a single straight line without destination control (<= 4)
- **Clause:** `5.6.1` (SP 7 page `2238`)
- **Parameter:** `lift_count` (`count`, `data_source=model`)
- **Comparison:** `<=` `4`
- **Applies When:** `{"min_height_gt_m": 15.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`5.6.1` (p. 2238):** The lifts should be easily accessible from all entrances to the building. For maximum efficiency, they should be grouped near the centre of the building. It is preferable not to have all the lifts out in straight line and, if possible, not more than four lifts should be arranged in this manner. If more than 4 lifts have to be grouped together in a straight line, then destination control systems would require to adopt. Further, the corridor should be wide enough to allow sufficient space for waiting passengers as well as for through passengers. In some cases, when there are more than three lifts, the alcove arrangement is recommended. With this arrangement, the lift alcove leads off the main corridor so that there is no interference by traffic to other groups or to other parts of the ground floor. This arrangement permits the narrowest possible corridors and saves space on the upper floors. Walking distance to the individual lift is reduced and passenger standing in the centre of the group can readily see all the lift doors and landing indicators. The ideal arrangement of the lifts depends upon the particular layout of the respective building and should be determined in every individual case. Some typical recommended arrangements are given in Fig. 2.
  - **`5.6.1` (p. 1919):** Any system where the design or placement of parts makes it unlikely that refrigerant will leak from a broken connection, seal, or component into the occupied space. Examples of low-probability systems include water-cooled chillers in machinery rooms.

## 17. `NBC_D5C_8_5_3_MECH_PARKING_VENT_AREA` — Automatic parking permanent ventilation cross-section (>= 0.15 sqm per space)
- **Clause:** `8.5.3` (SP 7 page `2456`)
- **Parameter:** `mech_parking_vent_sqm_per_space` (`sqm/space`, `data_source=input`)
- **Comparison:** `>=` `0.15`
- **Applies When:** `{"has_mech_parking": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`8.5.3` (p. 2456):** Permanent ventilation openings or ventilation shafts, with a total free cross-section of at least 0.15 m2 per parking space, shall be provided up to a height of 2 m to ensure proper air circulation. These provisions shall comply with the requirements outlined in the local building code to maintain safety standards and mitigate fire risks.
  - **`8.5.3` (p. 1255):** All external load-bearing members such as columns and walls shall be anchored or tied horizontally into the structure at each floor and roof level. The design force for the tie shall be greater of: a) 2Ft kN or Ls × (Ft/2.5) kN, whichever is less for a column or for each metre length, if there is a wall (Ls is the floor to ceiling height in metre); and b) 3 percent of the total ultimate vertical load in the column or wall at that level. For corner columns, this tie force should be provided in each of two directions approximately at right angles.

## 18. `NBC_E1_3_1_1_POTABLE_WATER_MIN` — Potable drinking water provision for occupied premises
- **Clause:** `3.1.1` (SP 7 page `2517`)
- **Parameter:** `drinking_water_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `1`
- **Applies When:** `{}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`3.1.1` (p. 2517):** All premises intended for human habitation, occupancy, or use shall be provided with supply of potable water. This water supply shall not be connected with unsafe water resources, nor shall it be subject to the hazards of backflow.
  - **`3.1.1` (p. 2468):** The following shall be the considerations for telecommunication spaces: a) Accessibility — Telecom spaces that are intended to serve multiple users should be located in common spaces that should be accessible through a common corridor or outside door. The space for each telecom service providers may be separated to the extent feasible by partitions for security reason and controlled access to their equipment. The telecommunication spaces should be accessible, but the access should be controlled against the unauthorized access (for example, with a lock and key arrangement or by an electronic access system). b) Acoustic noise levels — Acoustic noise levels in telecom spaces should be kept to a minimum by not collocating noise-generating equipment (for example, photocopy equipment, high-speed printers, and mechanical equipment). c) Administration — All pertinent documentation of deployment of telecom equipment and cables should be maintained by owner or agent when the installation is completed. All telecom spaces shall have appropriate signs to identify the space and should be included within the security plan of the building. There must be sufficient space between the equipment of different service providers for maintenance and better workmanship. d) Cable separation — Telecom cables should be separated from possible sources of electromagnetic interference (EMI) and from possible radio frequency interference (RFI). For safety purposes, power cables should be separated from telecom cables. e) Ceilings — The general requirements for ceilings in telecom spaces should include the following: 1) Generally, the minimum ceiling height shall be 2.4 m above finished floor. However, consideration may be given for having a 3 m ceiling height. 2) If suspended ceilings are provided, necessary rodent protection may be provided. 3) The ceiling finish should minimize dust and be light coloured to enhance the room lighting. f) Conduits, trays, slots, sleeves and ducts — Slot/sleeve systems should be located in places where pulling and termination of cables is easy to achieve. Bend radius requirements and service loop guidelines shall be considered. Sleeves and slots should not be left open after cable installation. All sleeves and slots shall be fire-stopped. (See also Part F ‘Fire and Life Safety’ of this NBCS for guidance purpose). The size and number of conduits or sleeves used for backbone pathways depends on the usable floor space served by the backbone distribution system. However, sleeves in multiple of 100 mm are recommended to serve a TR, ER or EF. Multiple telecom spaces on the same floor shall be interconnected with a minimum of one 75 mm conduit or a pathway that provides equivalent capacity. g) Dust and static electricity — Dust and static electricity should be avoided by: 1) Placing active printers outside of telecom spaces. 2) Treating floors, walls, and ceiling to minimize dust. h) Electrical power — When active equipment of TSPs or the building equipment (for example, PABX) are installed in TR/ER, etc, the telecom spaces shall be equipped to provide adequate electrical power with redundancy and sub-meters to each of the service providers at TRs and ERs. The recommendations are as under: 1) A power generator set should be considered if longer power interruptions are expected for which the battery backup is not adequate. Further, as telecom services are required on 24 × 7 basis, uninterrupted electrical power for telecom services shall be provided from local or central uninterrupted power supply (UPS) with adequate battery backup. Further, UPS arrangement may be extended to equipment in TE/corridors also. 2) Separate socket outlets for equipment, tools, test instruments, etc. 3) Separate electrical distribution panels that serve telecom equipment/spaces from those that serve other purposes are recommended. These should be clearly identified with proper sign writing. j) Prevention from flooding — Telecom spaces should be located above any threat of flooding. When locating telecom spaces where a threat of flooding is unavoidable, rack elevations may be designed so that active equipment and telecom components are placed above the threat level. Sometimes locating the ER/TR on a floor above ground floor may be safer. The locations that are below or adjacent to areas of potential water hazard (for example, restrooms, kitchens) should be avoided. Liquid carrying pipes (for example, water, waste, steam) should not be routed through, above, or in the walls encompassing the ICTs space. If due to unavoidable circumstances, liquid carrying pipes are passing through telecom spaces then these spaces may be preferably monitored for water seepage by deploying suitable water seepage detection system. Otherwise, regular watch may be kept to detect seepage. When air conditioning ducts are installed in telecom spaces, water dripping/leaking from AC vent should be controlled and, if required, monitored by water leaking system. Instructions for prevention from liquid cleaning agents, air purifying liquids, pest repellents and sprays usage should be indicated by proper sign writing. k) Lighting — Following are the important considerations for lighting of telecom spaces: 1) Locating light switches near the entrance(s) to the telecom space. 2) Coordinating the lighting layout with the planned equipment layout (especially overhead cable trays) to ensure that lighting is not obstructed. 3) Providing electrical power for the lighting and ICT equipment from different circuits. 4) Placing at least one light or set of lights on normal power and one light or set of lights on emergency/UPS power. 5) Using a light coloured finish on walls, floors, and cabinets to enhance room lighting. 6) Providing task lighting illumination at the point of cable termination. 7) Providing adequate lighting of spaces, which may be controlled by automated controllers such as building management system (BMS), if required, or ensured otherwise. Use of dimmers and occupancy sensors is not recommended. m) Location — All telecom spaces shall be located in areas that are best suited (preferably centrally located to reduce the cable length) to serve the occupants of a floor or building. The following shall be observed when locating the spaces: 1) Telecom spaces in multi-floor buildings should be aligned vertically. 2) Telecom spaces should be located in areas that are dedicated to telecom use. Equipment that is not related to the support of telecom spaces (for example, piping, duct work, distribution of building power) shall not be located in or pass through a telecom space. n) Environmental control — When active devices which are heat producing equipment are present, original equipment manufacturer (OEM) recommended temperature and humidity range should be maintained by adequate arrangement for heat dissipation. If environmental parameters are exceeded, an alarm should be activated. A positive pressure is required to be maintained with a minimum of one air change per hour in the telecom space. More stringent requirements may apply based on the equipment needs in the telecom space. It is recommended to have sufficient arrangements of air conditioners for cooling of telecommunication equipment housed or to be housed in telecom room and equipment room. p) Fire protection — The telecom spaces shall be equipped with adequate fire detection, alarm and suppression systems. (See also Part F ‘Fire and Life Safety’ of this NBCS for guidance purpose). Fire retardant cables are recommended to be used inside the building to reduce incidences of fire. q) Bonding and grounding — All equipment and cable shields shall be properly bonded to the telecom bonding and grounding infrastructure of the space (see 4.1 for details).

## 19. `NBC_E1_4_4_10_DOMESTIC_WATER_STORAGE` — Domestic water storage capacity (UGT + OHT = 2 days demand per Table 1)
- **Clause:** `4.1.2 & 4.4.10` (SP 7 page `2522`)
- **Parameter:** `domestic_water_tank_litres` (`litres`, `data_source=input`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"occupancies_not": ["Residential"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.1.2` (p. 2522):** Minimum requirements for water supply for buildings other than residences shall be in accordance with Table 1. The water demand for the laboratory facilities will depend on actual requirements based on functional point of view. [Table: see page image]
  - **`4.4.10` (p. 2527):** The quantity of water to be stored shall be calculated taking into account the following factors: a) hours of supply at sufficiently high pressure to fill up the overhead storage tanks; b) frequency of replenishment of overhead tanks, during the 24 h; c) rate and regularity of supply; and d) consequences of exhausting storage particularly in case of public buildings like hospitals. In case of intermittent water supply, the following guidelines should be adopted for calculation of capacity: 1) when the supply is from main OHT, such as in case of plotted development, the capacity of individual OHT may be taken as half a day demand; 2) in case of all the other buildings (apartments, hotels, hospitals, and commercial), the capacity of UGT and OHT may be taken as one and a half days and half a day demand. Wherever raw water and treated water are stored in separate UGTs, the combined storage capacity shall be of one and a half day’s demand; and 3) in case of sewage treatment plant, for treated water storage in respect of flushing, one-day flushing demand shall be stored in UGT or treated effluent storage tank, which is part of the plant, and half a day demand shall be stored in OHT. NOTES Minimum requirements for calculation of capacity of these storage tanks are as follows: 1 In case only OHT is provided, it may be taken as 33.33 to 50 percent of one day’s requirement. 2 In case of combined storage, that is UGT and OHT with gravity water supply system is provided, it may be taken as 150 percent of one day’s requirement for UGT and 50 percent of one day’s requirement for OHT. 3 In the case of hydro-pneumatic/pressurized water supply system from UGT, the storage of water in UGT to be considered as 200 percent of one day’s requirement. For additional requirement of water storage for firefighting purposes, reference may be made to Part F ‘Fire and Life Safety’ of this NBCS.
  - **`4.4.10` (p. 2234):** Building population for data centre is usually low, however data centre has requirement of freight lifts. The design of freight lift shall be based on the input from architect/owner on the class of loading, dimension details and weight of equipment to be taken in freight lifts. As the freight lift hoist-way size is very big and usage is not extensive, the lift car size and door should consider all possible designs to reduce hoist-way sizes and increase saleable area.
- **Lookup Table (`data/tables/part_e_sec1_table_1_water_demand.json`, `mode=domestic_water_2day_litres`, `verified=False`):**
```json
[
  {
    "sl_no": "i)",
    "building_type": "Factories with bathrooms",
    "basis": "per head",
    "domestic_l_per_day": 30,
    "flushing_l_per_day": 15,
    "total_l_per_day": 45
  },
  {
    "sl_no": "ii)",
    "building_type": "Factories without bathrooms",
    "basis": "per head",
    "domestic_l_per_day": 20,
    "flushing_l_per_day": 10,
    "total_l_per_day": 30
  },
  {
    "sl_no": "iii)(a)",
    "building_type": "Hospital (<= 100 beds)",
    "basis": "per bed",
    "domestic_l_per_day": 230,
    "flushing_l_per_day": 110,
    "total_l_per_day": 340
  },
  {
    "sl_no": "iii)(b)",
    "building_type": "Hospital (> 100 beds)",
    "basis": "per bed",
    "domestic_l_per_day": 300,
    "flushing_l_per_day": 150,
    "total_l_per_day": 450
  },
  {
    "sl_no": "iii)(c)",
    "building_type": "Hospital OPD",
    "basis": "per bed",
    "domestic_l_per_day": 10,
    "flushing_l_per_day": 5,
    "total_l_per_day": 15
  },
  {
    "sl_no": "iv)",
    "building_type": "Nurses' homes and medical quarters",
    "basis": "per head",
    "domestic_l_per_day": 90,
    "flushing_l_per_day": 45,
    "total_l_per_day": 135
  },
  {
    "sl_no": "v)",
    "building_type": "Hostels",
    "basis": "per head",
    "domestic_l_per_day": 90,
    "flushing_l_per_day": 45,
    "total_l_per_day": 135
  },
  {
    "sl_no": "vi)",
    "building_type": "Hotel (up to 3 star, without bathtub)",
    "basis": "per head",
    "domestic_l_per_day": 120,
    "flushing_l_per_day": 60,
    "total_l_per_day": 180
  },
  {
    "sl_no": "vii)",
    "building_type": "Hotel (4 star and above, without bathtub)",
    "basis": "per head",
    "domestic_l_per_day": 260,
    "flushing_l_per_day": 60,
    "total_l_per_day": 320
  },
  {
    "sl_no": "viii)",
    "building_type": "Hotel with bathtub",
    "basis": "per head",
    "domestic_l_per_day": 320,
    "flushing_l_per_day": 60,
    "total_l_per_day": 380
  },
  {
    "sl_no": "ix)",
    "building_type": "Banquet area",
    "basis": "per head",
    "domestic_l_per_day": 30,
    "flushing_l_per_day": 15,
    "total_l_per_day": 45
  },
  {
    "sl_no": "xii)",
    "building_type": "Offices (including canteen)",
    "basis": "per head",
    "domestic_l_per_day": 25,
    "flushing_l_per_day": 20,
    "total_l_per_day": 45
  },
  {
    "sl_no": "xiii)(a)",
    "building_type": "Restaurants",
    "basis": "per seat",
    "domestic_l_per_day": 55,
    "flushing_l_per_day": 15,
    "total_l_per_day": 70
  },
  {
    "sl_no": "xiii)(b)",
    "building_type": "Food court",
    "basis": "per seat",
    "domestic_l_per_day": 25,
    "flushing_l_per_day": 10,
    "total_l_per_day": 35
  },
  {
    "sl_no": "xv)",
    "building_type": "Cinemas, concert halls, theatres, multiplex",
    "basis": "per seat",
    "domestic_l_per_day": 5,
    "flushing_l_per_day": 10,
    "total_l_per_day": 15
  },
  {
    "sl_no": "xvi)(a)",
    "building_type": "Schools/Educational (without boarding)",
    "basis": "per head",
    "domestic_l_per_day": 25,
    "flushing_l_per_day": 20,
    "total_l_per_day": 45
  },
  {
    "sl_no": "xvi)(b)",
    "building_type": "Schools/Educational (with boarding)",
    "basis": "per head",
    "domestic_l_per_day": 90,
    "flushing_l_per_day": 45,
    "total_l_per_day": 135
  },
  {
    "sl_no": "xvii)(a)",
    "building_type": "Shopping and retail (mall) - Staff",
    "basis": "per head",
    "domestic_l_per_day": 25,
    "flushing_l_per_day": 20,
    "total_l_per_day": 45
  },
  {
    "sl_no": "xvii)(b)",
    "building_type": "Shopping and retail (mall) - Visitors",
    "basis": "per head",
    "domestic_l_per_day": 5,
    "flushing_l_per_day": 10,
    "total_l_per_day": 15
  }
]
```

## 20. `NBC_E2_4_2_2_RES_WC_MIN` — Residential dwelling minimum water closet (WC) provision (>= 1)
- **Clause:** `4.2.2` (SP 7 page `2590`)
- **Parameter:** `wc_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `1`
- **Applies When:** `{"occupancies": ["Residential"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.2` (p. 2590):** Each dwelling unit on premises (abutting on a sewer or with a private sewage disposal system) shall have at least one water closet, one kitchen wash place or a sink, and one bathing place or shower to meet the basic requirements of sanitation and personal hygiene. In case of a group housing, the requirements relating to toilet or sanitary room and kitchen as given in good practice [E-2(2)] shall also be complied with.
  - **`4.2.2` (p. 2524):** The water supplied shall be free from pathogenic organisms, clear, free from undesirable taste and odour, neither corrosive nor scale forming and free from minerals which could produce undesirable physiological effects. The quality of water to be used for drinking shall be as per accepted standard [E-1(6)].

## 21. `NBC_E2_4_2_2_RES_KITCHEN_SINK_MIN` — Residential dwelling minimum kitchen sink / wash place (>= 1)
- **Clause:** `4.2.2` (SP 7 page `2590`)
- **Parameter:** `kitchen_sink_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `1`
- **Applies When:** `{"occupancies": ["Residential"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.2` (p. 2590):** Each dwelling unit on premises (abutting on a sewer or with a private sewage disposal system) shall have at least one water closet, one kitchen wash place or a sink, and one bathing place or shower to meet the basic requirements of sanitation and personal hygiene. In case of a group housing, the requirements relating to toilet or sanitary room and kitchen as given in good practice [E-2(2)] shall also be complied with.
  - **`4.2.2` (p. 2524):** The water supplied shall be free from pathogenic organisms, clear, free from undesirable taste and odour, neither corrosive nor scale forming and free from minerals which could produce undesirable physiological effects. The quality of water to be used for drinking shall be as per accepted standard [E-1(6)].

## 22. `NBC_E2_4_2_2_RES_BATH_SHOWER_MIN` — Residential dwelling minimum bathing place / shower (>= 1)
- **Clause:** `4.2.2` (SP 7 page `2590`)
- **Parameter:** `bath_shower_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `1`
- **Applies When:** `{"occupancies": ["Residential"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.2` (p. 2590):** Each dwelling unit on premises (abutting on a sewer or with a private sewage disposal system) shall have at least one water closet, one kitchen wash place or a sink, and one bathing place or shower to meet the basic requirements of sanitation and personal hygiene. In case of a group housing, the requirements relating to toilet or sanitary room and kitchen as given in good practice [E-2(2)] shall also be complied with.
  - **`4.2.2` (p. 2524):** The water supplied shall be free from pathogenic organisms, clear, free from undesirable taste and odour, neither corrosive nor scale forming and free from minerals which could produce undesirable physiological effects. The quality of water to be used for drinking shall be as per accepted standard [E-1(6)].

## 23. `NBC_E2_4_2_3_RES_WASH_BASIN_MIN` — Minimum wash basin / lavatory cleaning fixture (>= 1)
- **Clause:** `4.2.3 & 3.1.5` (SP 7 page `2590`)
- **Parameter:** `wash_basin_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `1`
- **Applies When:** `{}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.3` (p. 2590):** All other structures for human occupancy or use on premises (abutting on a sewer or with a private sewage disposal system) shall have adequate sanitary facilities, but in no case less than one water closet and one other fixture for cleaning purposes.
  - **`4.2.3` (p. 2524):** For purposes other than drinking, water if supplied separately, shall be absolutely safe from bacteriological contamination so as to ensure that there is no danger to the health of the users due to such contaminants. For purposes other than drinking, where there is an overall risk of legionella growth, it is advisable that for cold water supplies, the temperature does not exceed 20 °C and a minimum temperature of 50 °C for hot water supplies be maintained at all points of network so as to ensure that it is absolutely safe from bacteriological contamination and there is no danger to the health of the users due to such contaminants.
  - **`3.1.5` (p. 2585):** Each dwelling unit on premises (abutting on a sewer or with a private sewage disposal system) shall have at least one water closet, one kitchen wash place or a sink and one bathing place or shower to meet the basic requirements of sanitation and personal hygiene. In case of a group housing, the requirements relating to toilet or sanitary room and kitchen as given in good practice [E-2(2)] shall also be complied with.
  - **`3.1.5` (p. 2518):** It is recommended that each dwelling unit should have at least one water closet, one lavatory, one kitchen wash place or a sink, and one bathing place or shower to meet the basic requirements of sanitation and personal hygiene. In case of a group housing, the requirements relating to toilet or sanitary room and kitchen as given in good practice [E-1(3)] shall also be complied with.

## 24. `NBC_E2_4_2_5_1_NONRES_WC_POPULATION` — Non-residential WC count by population (Part E Sec 2 Tables 1-15)
- **Clause:** `4.2.5.1` (SP 7 page `2590`)
- **Parameter:** `wc_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"occupancies": ["Educational", "Institutional", "Assembly", "Business", "Mercantile"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.5.1` (p. 2590):** The requirements for fitments for drainage and sanitation in the case of buildings other than residences shall be in accordance with Table 1 to Table 17. The accessibility requirements for provision of these facilities for persons with disabilities shall be in accordance with good practice [E-2(2)]. The following shall be, in addition, taken into consideration: a) The figures shown are based upon one (1) fixture being the minimum required for the number of persons indicated or part thereof; b) Building categories not included in the tables shall be considered separately by the Authority; c) Drinking fountains shall not be installed in the toilets; d) Where there is the danger of exposure to skin contamination with poisonous, infectious or irritating material, washbasin with eye wash jet and an emergency shower (safety shower with eye wash unit) located in an area accessible at all times with the passage/right of way suitable for access to a wheel chair, shall be provided; e) When applying the provision of these tables for providing the number of fixtures, consideration shall be given to the accessibility of the fixtures. Using purely numerical basis may not result in an installation suited to the need of a specific building. For example, schools should be provided with toilet facilities on each floor. Similarly, toilet facilities shall be provided for temporary workmen employed in any establishment according to the needs; and in any case one WC and one washbasin shall be provided; f) All buildings used for human habitation for dwelling, work, occupation, medical care or any purpose detailed in the various tables, abutting a public sewer or a private sewage disposal system, shall be provided with minimum sanitary facilities as per the schedule in the tables. In case the disposal facilities are not available, they shall be provided as a part of the building design for ensuring high standards of sanitary conditions in accordance with this Section; g) Workplaces where crèches are provided, they shall be provided with one WC for 10 persons or part thereof, one wash basin for 15 persons or part thereof, one kitchen sink with floor trap for preparing food/milk preparations. The sink provided shall with a drinking water tap; h) In all types of buildings, individual toilets and pantry should be provided for executives, and for meeting/seminar/conference rooms, etc as per the user requirement; j) Where food is consumed indoors, water stations and handwashing points may be provided in place of drinking water fountains; and k) All public areas where floating population is expected need to provide low-mounted urinals and washbasins for children/dwarfs, at least 1 percent or 10 percent of the total. [Table: see page image] 1 Staff and public toilet utilities are generally common in office buildings. Where public toilets are to be provided independently, similar requirements as that of staff toilet may be provided. 2 Space for one janitor per toilet core shall to be planned. 3 The male population may be assumed as half and the female population as half. SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image]
  - **`4.2.5.1` (p. 1570):** obstructions. The values shall be corrected for the presence of window bars, glazing and external obstructions, if any. This assumes the maintenance of a regular cleaning schedule.
- **Lookup Table (`data/tables/part_e_sec2_sanitary_fixtures.json`, `mode=sanitary_wc_count`, `verified=False`):**
```json
[
  {
    "occupancy_group": "Business",
    "table_ref": "Table 1 (Office Buildings)",
    "page": 2591,
    "male_persons_per_wc": 25,
    "female_persons_per_wc": 15,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 6,
    "persons_per_wash_basin": 25,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Educational",
    "table_ref": "Table 13 (Schools, Colleges and Educational Institutions - Non-Residential)",
    "page": 2603,
    "male_persons_per_wc": 40,
    "female_persons_per_wc": 25,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 0,
    "male_persons_per_wash_basin": 60,
    "female_persons_per_wash_basin": 40,
    "persons_per_wash_basin": 50,
    "persons_per_drinking_fountain": 50,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Institutional",
    "table_ref": "Table 6 (Hospitals with Indoor Patient Wards)",
    "page": 2596,
    "male_persons_per_wc": 5,
    "female_persons_per_wc": 5,
    "male_persons_per_urinal": 15,
    "male_urinal_exempt_up_to": 0,
    "persons_per_wash_basin": 15,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Assembly",
    "table_ref": "Table 4 (Cinema, Multiplex, Concerts, Convention Halls, Theatres)",
    "page": 2594,
    "male_persons_per_wc": 100,
    "female_persons_per_wc": 25,
    "male_persons_per_urinal": 25,
    "male_urinal_exempt_up_to": 0,
    "persons_per_wash_basin": 200,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Mercantile",
    "table_ref": "Table 15 Note 1 & Table 1 (Market / Commercial)",
    "page": 2605,
    "male_persons_per_wc": 25,
    "female_persons_per_wc": 15,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 6,
    "persons_per_wash_basin": 25,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Residential_Hostel",
    "table_ref": "Table 14 (Hostels)",
    "page": 2604,
    "male_persons_per_wc": 8,
    "female_persons_per_wc": 6,
    "male_persons_per_urinal": 25,
    "male_urinal_exempt_up_to": 0,
    "male_persons_per_wash_basin": 8,
    "female_persons_per_wash_basin": 6,
    "persons_per_wash_basin": 8,
    "persons_per_drinking_fountain": 50,
    "cleaners_sink_per_floor": 1
  }
]
```

## 25. `NBC_E2_4_2_5_1_NONRES_URINAL_POPULATION` — Non-residential Male Urinal count by population (Part E Sec 2 Tables 1-15)
- **Clause:** `4.2.5.1` (SP 7 page `2590`)
- **Parameter:** `urinal_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"occupancies": ["Educational", "Institutional", "Assembly", "Business", "Mercantile"], "min_male_pop_for_urinal": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.5.1` (p. 2590):** The requirements for fitments for drainage and sanitation in the case of buildings other than residences shall be in accordance with Table 1 to Table 17. The accessibility requirements for provision of these facilities for persons with disabilities shall be in accordance with good practice [E-2(2)]. The following shall be, in addition, taken into consideration: a) The figures shown are based upon one (1) fixture being the minimum required for the number of persons indicated or part thereof; b) Building categories not included in the tables shall be considered separately by the Authority; c) Drinking fountains shall not be installed in the toilets; d) Where there is the danger of exposure to skin contamination with poisonous, infectious or irritating material, washbasin with eye wash jet and an emergency shower (safety shower with eye wash unit) located in an area accessible at all times with the passage/right of way suitable for access to a wheel chair, shall be provided; e) When applying the provision of these tables for providing the number of fixtures, consideration shall be given to the accessibility of the fixtures. Using purely numerical basis may not result in an installation suited to the need of a specific building. For example, schools should be provided with toilet facilities on each floor. Similarly, toilet facilities shall be provided for temporary workmen employed in any establishment according to the needs; and in any case one WC and one washbasin shall be provided; f) All buildings used for human habitation for dwelling, work, occupation, medical care or any purpose detailed in the various tables, abutting a public sewer or a private sewage disposal system, shall be provided with minimum sanitary facilities as per the schedule in the tables. In case the disposal facilities are not available, they shall be provided as a part of the building design for ensuring high standards of sanitary conditions in accordance with this Section; g) Workplaces where crèches are provided, they shall be provided with one WC for 10 persons or part thereof, one wash basin for 15 persons or part thereof, one kitchen sink with floor trap for preparing food/milk preparations. The sink provided shall with a drinking water tap; h) In all types of buildings, individual toilets and pantry should be provided for executives, and for meeting/seminar/conference rooms, etc as per the user requirement; j) Where food is consumed indoors, water stations and handwashing points may be provided in place of drinking water fountains; and k) All public areas where floating population is expected need to provide low-mounted urinals and washbasins for children/dwarfs, at least 1 percent or 10 percent of the total. [Table: see page image] 1 Staff and public toilet utilities are generally common in office buildings. Where public toilets are to be provided independently, similar requirements as that of staff toilet may be provided. 2 Space for one janitor per toilet core shall to be planned. 3 The male population may be assumed as half and the female population as half. SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image]
  - **`4.2.5.1` (p. 1570):** obstructions. The values shall be corrected for the presence of window bars, glazing and external obstructions, if any. This assumes the maintenance of a regular cleaning schedule.
- **Lookup Table (`data/tables/part_e_sec2_sanitary_fixtures.json`, `mode=sanitary_urinal_count`, `verified=False`):**
```json
[
  {
    "occupancy_group": "Business",
    "table_ref": "Table 1 (Office Buildings)",
    "page": 2591,
    "male_persons_per_wc": 25,
    "female_persons_per_wc": 15,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 6,
    "persons_per_wash_basin": 25,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Educational",
    "table_ref": "Table 13 (Schools, Colleges and Educational Institutions - Non-Residential)",
    "page": 2603,
    "male_persons_per_wc": 40,
    "female_persons_per_wc": 25,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 0,
    "male_persons_per_wash_basin": 60,
    "female_persons_per_wash_basin": 40,
    "persons_per_wash_basin": 50,
    "persons_per_drinking_fountain": 50,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Institutional",
    "table_ref": "Table 6 (Hospitals with Indoor Patient Wards)",
    "page": 2596,
    "male_persons_per_wc": 5,
    "female_persons_per_wc": 5,
    "male_persons_per_urinal": 15,
    "male_urinal_exempt_up_to": 0,
    "persons_per_wash_basin": 15,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Assembly",
    "table_ref": "Table 4 (Cinema, Multiplex, Concerts, Convention Halls, Theatres)",
    "page": 2594,
    "male_persons_per_wc": 100,
    "female_persons_per_wc": 25,
    "male_persons_per_urinal": 25,
    "male_urinal_exempt_up_to": 0,
    "persons_per_wash_basin": 200,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Mercantile",
    "table_ref": "Table 15 Note 1 & Table 1 (Market / Commercial)",
    "page": 2605,
    "male_persons_per_wc": 25,
    "female_persons_per_wc": 15,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 6,
    "persons_per_wash_basin": 25,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Residential_Hostel",
    "table_ref": "Table 14 (Hostels)",
    "page": 2604,
    "male_persons_per_wc": 8,
    "female_persons_per_wc": 6,
    "male_persons_per_urinal": 25,
    "male_urinal_exempt_up_to": 0,
    "male_persons_per_wash_basin": 8,
    "female_persons_per_wash_basin": 6,
    "persons_per_wash_basin": 8,
    "persons_per_drinking_fountain": 50,
    "cleaners_sink_per_floor": 1
  }
]
```

## 26. `NBC_E2_4_2_5_1_NONRES_BASIN_POPULATION` — Non-residential Wash Basin count by population (Part E Sec 2 Tables 1-15)
- **Clause:** `4.2.5.1` (SP 7 page `2590`)
- **Parameter:** `wash_basin_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"occupancies": ["Educational", "Institutional", "Assembly", "Business", "Mercantile"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.5.1` (p. 2590):** The requirements for fitments for drainage and sanitation in the case of buildings other than residences shall be in accordance with Table 1 to Table 17. The accessibility requirements for provision of these facilities for persons with disabilities shall be in accordance with good practice [E-2(2)]. The following shall be, in addition, taken into consideration: a) The figures shown are based upon one (1) fixture being the minimum required for the number of persons indicated or part thereof; b) Building categories not included in the tables shall be considered separately by the Authority; c) Drinking fountains shall not be installed in the toilets; d) Where there is the danger of exposure to skin contamination with poisonous, infectious or irritating material, washbasin with eye wash jet and an emergency shower (safety shower with eye wash unit) located in an area accessible at all times with the passage/right of way suitable for access to a wheel chair, shall be provided; e) When applying the provision of these tables for providing the number of fixtures, consideration shall be given to the accessibility of the fixtures. Using purely numerical basis may not result in an installation suited to the need of a specific building. For example, schools should be provided with toilet facilities on each floor. Similarly, toilet facilities shall be provided for temporary workmen employed in any establishment according to the needs; and in any case one WC and one washbasin shall be provided; f) All buildings used for human habitation for dwelling, work, occupation, medical care or any purpose detailed in the various tables, abutting a public sewer or a private sewage disposal system, shall be provided with minimum sanitary facilities as per the schedule in the tables. In case the disposal facilities are not available, they shall be provided as a part of the building design for ensuring high standards of sanitary conditions in accordance with this Section; g) Workplaces where crèches are provided, they shall be provided with one WC for 10 persons or part thereof, one wash basin for 15 persons or part thereof, one kitchen sink with floor trap for preparing food/milk preparations. The sink provided shall with a drinking water tap; h) In all types of buildings, individual toilets and pantry should be provided for executives, and for meeting/seminar/conference rooms, etc as per the user requirement; j) Where food is consumed indoors, water stations and handwashing points may be provided in place of drinking water fountains; and k) All public areas where floating population is expected need to provide low-mounted urinals and washbasins for children/dwarfs, at least 1 percent or 10 percent of the total. [Table: see page image] 1 Staff and public toilet utilities are generally common in office buildings. Where public toilets are to be provided independently, similar requirements as that of staff toilet may be provided. 2 Space for one janitor per toilet core shall to be planned. 3 The male population may be assumed as half and the female population as half. SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image]
  - **`4.2.5.1` (p. 1570):** obstructions. The values shall be corrected for the presence of window bars, glazing and external obstructions, if any. This assumes the maintenance of a regular cleaning schedule.
- **Lookup Table (`data/tables/part_e_sec2_sanitary_fixtures.json`, `mode=sanitary_wash_basin_count`, `verified=False`):**
```json
[
  {
    "occupancy_group": "Business",
    "table_ref": "Table 1 (Office Buildings)",
    "page": 2591,
    "male_persons_per_wc": 25,
    "female_persons_per_wc": 15,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 6,
    "persons_per_wash_basin": 25,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Educational",
    "table_ref": "Table 13 (Schools, Colleges and Educational Institutions - Non-Residential)",
    "page": 2603,
    "male_persons_per_wc": 40,
    "female_persons_per_wc": 25,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 0,
    "male_persons_per_wash_basin": 60,
    "female_persons_per_wash_basin": 40,
    "persons_per_wash_basin": 50,
    "persons_per_drinking_fountain": 50,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Institutional",
    "table_ref": "Table 6 (Hospitals with Indoor Patient Wards)",
    "page": 2596,
    "male_persons_per_wc": 5,
    "female_persons_per_wc": 5,
    "male_persons_per_urinal": 15,
    "male_urinal_exempt_up_to": 0,
    "persons_per_wash_basin": 15,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Assembly",
    "table_ref": "Table 4 (Cinema, Multiplex, Concerts, Convention Halls, Theatres)",
    "page": 2594,
    "male_persons_per_wc": 100,
    "female_persons_per_wc": 25,
    "male_persons_per_urinal": 25,
    "male_urinal_exempt_up_to": 0,
    "persons_per_wash_basin": 200,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Mercantile",
    "table_ref": "Table 15 Note 1 & Table 1 (Market / Commercial)",
    "page": 2605,
    "male_persons_per_wc": 25,
    "female_persons_per_wc": 15,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 6,
    "persons_per_wash_basin": 25,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Residential_Hostel",
    "table_ref": "Table 14 (Hostels)",
    "page": 2604,
    "male_persons_per_wc": 8,
    "female_persons_per_wc": 6,
    "male_persons_per_urinal": 25,
    "male_urinal_exempt_up_to": 0,
    "male_persons_per_wash_basin": 8,
    "female_persons_per_wash_basin": 6,
    "persons_per_wash_basin": 8,
    "persons_per_drinking_fountain": 50,
    "cleaners_sink_per_floor": 1
  }
]
```

## 27. `NBC_E2_4_2_5_1_CLEANERS_SINK_PER_FLOOR` — Cleaner's sink provision (1 per floor for non-residential buildings)
- **Clause:** `4.2.5.1` (SP 7 page `2591`)
- **Parameter:** `cleaners_sink_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"occupancies": ["Educational", "Institutional", "Assembly", "Business", "Mercantile"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.5.1` (p. 2590):** The requirements for fitments for drainage and sanitation in the case of buildings other than residences shall be in accordance with Table 1 to Table 17. The accessibility requirements for provision of these facilities for persons with disabilities shall be in accordance with good practice [E-2(2)]. The following shall be, in addition, taken into consideration: a) The figures shown are based upon one (1) fixture being the minimum required for the number of persons indicated or part thereof; b) Building categories not included in the tables shall be considered separately by the Authority; c) Drinking fountains shall not be installed in the toilets; d) Where there is the danger of exposure to skin contamination with poisonous, infectious or irritating material, washbasin with eye wash jet and an emergency shower (safety shower with eye wash unit) located in an area accessible at all times with the passage/right of way suitable for access to a wheel chair, shall be provided; e) When applying the provision of these tables for providing the number of fixtures, consideration shall be given to the accessibility of the fixtures. Using purely numerical basis may not result in an installation suited to the need of a specific building. For example, schools should be provided with toilet facilities on each floor. Similarly, toilet facilities shall be provided for temporary workmen employed in any establishment according to the needs; and in any case one WC and one washbasin shall be provided; f) All buildings used for human habitation for dwelling, work, occupation, medical care or any purpose detailed in the various tables, abutting a public sewer or a private sewage disposal system, shall be provided with minimum sanitary facilities as per the schedule in the tables. In case the disposal facilities are not available, they shall be provided as a part of the building design for ensuring high standards of sanitary conditions in accordance with this Section; g) Workplaces where crèches are provided, they shall be provided with one WC for 10 persons or part thereof, one wash basin for 15 persons or part thereof, one kitchen sink with floor trap for preparing food/milk preparations. The sink provided shall with a drinking water tap; h) In all types of buildings, individual toilets and pantry should be provided for executives, and for meeting/seminar/conference rooms, etc as per the user requirement; j) Where food is consumed indoors, water stations and handwashing points may be provided in place of drinking water fountains; and k) All public areas where floating population is expected need to provide low-mounted urinals and washbasins for children/dwarfs, at least 1 percent or 10 percent of the total. [Table: see page image] 1 Staff and public toilet utilities are generally common in office buildings. Where public toilets are to be provided independently, similar requirements as that of staff toilet may be provided. 2 Space for one janitor per toilet core shall to be planned. 3 The male population may be assumed as half and the female population as half. SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image] SECTION 2 DRAINAGE AND SANITATION [Table: see page image]
  - **`4.2.5.1` (p. 1570):** obstructions. The values shall be corrected for the presence of window bars, glazing and external obstructions, if any. This assumes the maintenance of a regular cleaning schedule.
- **Lookup Table (`data/tables/part_e_sec2_sanitary_fixtures.json`, `mode=sanitary_cleaners_sink_count`, `verified=False`):**
```json
[
  {
    "occupancy_group": "Business",
    "table_ref": "Table 1 (Office Buildings)",
    "page": 2591,
    "male_persons_per_wc": 25,
    "female_persons_per_wc": 15,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 6,
    "persons_per_wash_basin": 25,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Educational",
    "table_ref": "Table 13 (Schools, Colleges and Educational Institutions - Non-Residential)",
    "page": 2603,
    "male_persons_per_wc": 40,
    "female_persons_per_wc": 25,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 0,
    "male_persons_per_wash_basin": 60,
    "female_persons_per_wash_basin": 40,
    "persons_per_wash_basin": 50,
    "persons_per_drinking_fountain": 50,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Institutional",
    "table_ref": "Table 6 (Hospitals with Indoor Patient Wards)",
    "page": 2596,
    "male_persons_per_wc": 5,
    "female_persons_per_wc": 5,
    "male_persons_per_urinal": 15,
    "male_urinal_exempt_up_to": 0,
    "persons_per_wash_basin": 15,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Assembly",
    "table_ref": "Table 4 (Cinema, Multiplex, Concerts, Convention Halls, Theatres)",
    "page": 2594,
    "male_persons_per_wc": 100,
    "female_persons_per_wc": 25,
    "male_persons_per_urinal": 25,
    "male_urinal_exempt_up_to": 0,
    "persons_per_wash_basin": 200,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Mercantile",
    "table_ref": "Table 15 Note 1 & Table 1 (Market / Commercial)",
    "page": 2605,
    "male_persons_per_wc": 25,
    "female_persons_per_wc": 15,
    "male_persons_per_urinal": 20,
    "male_urinal_exempt_up_to": 6,
    "persons_per_wash_basin": 25,
    "persons_per_drinking_fountain": 100,
    "cleaners_sink_per_floor": 1
  },
  {
    "occupancy_group": "Residential_Hostel",
    "table_ref": "Table 14 (Hostels)",
    "page": 2604,
    "male_persons_per_wc": 8,
    "female_persons_per_wc": 6,
    "male_persons_per_urinal": 25,
    "male_urinal_exempt_up_to": 0,
    "male_persons_per_wash_basin": 8,
    "female_persons_per_wash_basin": 6,
    "persons_per_wash_basin": 8,
    "persons_per_drinking_fountain": 50,
    "cleaners_sink_per_floor": 1
  }
]
```

## 28. `NBC_E3_4_3_1_REFUSE_CHUTE_OVER_5_STOREYS` — Refuse chute or waste dumb-waiter system for buildings > 5 storeys
- **Clause:** `4.3.1 & 4.4` (SP 7 page `2693`)
- **Parameter:** `refuse_chute_present` (`bool`, `data_source=input`)
- **Comparison:** `==` `1`
- **Applies When:** `{"min_storeys_gt": 5}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.3.1` (p. 2693):** Refuse chute system is a convenient and safe mode of transportation and collection of domestic solid wastes from buildings exceeding 5 storeys from floors at different heights. The refuse is received from the successive floor through the inlets located on the vertical system of pipes that convey refuse through it and discharge it into the collecting chamber, located at ground level, from where the refuse is cleared at suitable intervals. This system has got four functionally important components, namely, the chutes, the inlet hopper, the collection chamber and the cleaning and disinfecting arrangements. The chute may be carried through service shafts meant for carrying drainage pipes. However, the location shall be mostly determined by the position of the inlet hopper and the collecting chamber that is most convenient for the user. It should also be considered to locate the chute away from living rooms in order to avoid noise and smell nuisance. The internal diameter of the chute shall be at least 300 mm. In individual chute system, the inlet hopper shall be located in the passage near the kitchen and in the common chute system towards the end of the common passage. Natural ventilation should be adequate to prevent any possible odour nuisance. There should be adequate lighting at this location. For ground floor (floor 1), the inlet hoppers may be placed at a higher level, but should be easily accessible. The access to the refuse chute shall be provided from well ventilated and well illuminated common corridor or lobby and preferably it should not be located opposite or adjacent to entry of individual flats or lift.
  - **`4.3.1` (p. 2607):** All materials, fittings and sanitary appliances shall conform to Part B ‘Building Materials’ of this NBCS.
  - **`4.4` (p. 2695):** In high rise buildings with more than 5 storeys, electrically operated dumb-waiters may be used for carrying domestic garbage in packets or closed containers. For handling of garbage by dumb-waiters in a building, a garbage chamber shall have to be provided either at ground floor or basement level and the provisions of garbage collection chamber for chute as given in 4.3 shall apply. 5 ASSESSMENT OF PER CAPITA WASTE QUANTITY
  - **`4.4` (p. 2712):** Underground shut-off valves shall be located in a covered durable curb box, manhole, vault or stand pipe which is designed to permit ready operation of the valve and the covers of which shall be clearly marked ‘Gas’. 5 EXISTING WORK Nothing herein shall prohibit the continued use of existing system of the gas piping without further inspection or test, unless the Authority has reason to believe that defects which make the system dangerous to life or property exist. 6 RULES FOR TURNING GAS ON

## 29. `NBC_E1_4_4_8_OHT_CLEARANCE_ABOVE_FIXTURE` — Overhead water tank outlet elevation above highest top-floor fixture (>= 2.0 m)
- **Clause:** `4.4.8` (SP 7 page `2527`)
- **Parameter:** `oht_head_above_fixture_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `2.0`
- **Applies When:** `{"has_oht": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.8` (p. 2527):** In case of overhead tanks, bottom of the tanks shall be placed clear off the terrace slab such that the elevation difference between the outlet pipe of the tank and the highest fixture at the top floor of the building is minimum 2 m, which shall also prevent leakage into the structural slab. In tall buildings, the top of the tank shall be provided with the safe ladder or staircase. The top slab shall be provided with railing or a parapet wall.
  - **`4.4.8` (p. 2234):** When car lifts or ramps are the means for parking the cars, then means would need to be provided for the movement of passengers from and to the parking floors. If the main building lifts also serve the parking floors, it is to be noted that, performance will be adversely impacted due to multiple entry floors. Additional entry floors will also affect the security of the building. It is therefore recommended that separate lifts should be considered to move passengers. If separate parking lifts are provided, the basic RTT equation of 4.2.5 may be used. Average vehicle occupancy may be considered as 1.5 per car for office car parks, 4 for airports and retail and 2 elsewhere. For high end residential building or private building, usually drivers would be accessing parking level, hence for such luxury building 1 person (driver) per car can be considered.

## 30. `NBC_E1_4_4_7_UGT_OVERFLOW_HEIGHT` — Underground water tank overflow pipe height above external ground (>= 0.60 m)
- **Clause:** `4.4.7` (SP 7 page `2527`)
- **Parameter:** `ugt_overflow_height_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `0.6`
- **Applies When:** `{"has_ugt": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.7` (p. 2527):** In the case of underground storage tanks, the design of the tank shall be such as to provide for the draining of the tank when necessary and water shall not be allowed to collect around the tank. The tank shall be perfectly water-proof and shall be provided with a cement concrete cover, having a manhole opening, with a properly fitting hinged cast iron cover on a leak-proof cast iron frame. The underground tanks should not be located in low lying areas or near any public or private sewer, septic tank, leaching pool or soakage pit to prevent any contamination. The overflow of the tank should be well above (preferably 600 mm) the external surface level and terminate as a warning pipe with a mosquito proof grating. Care shall be taken to prevent backflow of local surface water into the tank in case of local flooding. Otherwise the overflow shall be terminated in a safer manner as per the site conditions. For tanks with at least one side exposed to a basement, it is safer to discharge the overflow into the basement level. The tank top slab shall also be designed to carry the load due to fire tender movement where anticipated as in the case of an extended basement. There should be no common wall between the tanks storing safe water and tanks storing water from unsafe sources.
  - **`4.4.7` (p. 2234):** Multi-level car parks may be standalone public car parks or attached to office, retail or residential complexes. These car parks may be fully automated where drivers would leave the cars inside or on a trolley at the entry floor and the car is parked and retrieved automatically. The other alternative would be for the use of car lifts and/or ramps. When the movement of the cars is dependent on car lifts, detailed study has to be carried out to establish the required number of car lifts ensuring that average car retrieval/parking time does not exceed 2 min. The sizing of the car lifts has to be adequate to fit the largest vehicle that is intended to be transported as well as adequate space to enable opening of the doors to enable evacuation of passengers in the eventuality of an entrapment. Designers will also need to take into account the probability of queues developing and provide for holding lanes. For luxury/ high end residential buildings the car parking provision may exceed the total resident count of building. Where there are no separate shuttle lifts for parking floors, designer need to consider the movement of drivers in passenger lifts. When parking count exceeds the count of residents, the entrance bias should be calculated with assumption of certain percentage of total parking from each entry level.

## 31. `NBC_E3_4_3_2_REFUSE_CHUTE_EXHAUST_ACPH` — Refuse chute mechanical exhaust ventilation rate (25 to 35 ACPH)
- **Clause:** `4.3.2(b)` (SP 7 page `2694`)
- **Parameter:** `refuse_chute_exhaust_acph` (`ACPH`, `data_source=input`)
- **Comparison:** `between` `[25.0, 35.0]`
- **Applies When:** `{"min_storeys_gt": 5}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.3.2` (p. 2694):** Opening, with top or bottom hinged shutters with appropriate lockable latch, shall be provided for convenient accessing of the refuse chute by users. It facilitates total building garbage collection at one single point and provides separate collection for dry and wet garbage. The opening of the refuse chute may have separate receptacles for both wet and dry waste. Mixed waste disposal may not be allowed. For wet waste, there should be a provision for collection of leachate. Chute system shall have the following features: a) Sanitation system for internal cleaning of chutes, with sprinklers at every floor intake level, with disinfectant cleaning, which may preferably be automatic in operation; b) Exhaust system with 25 to 35 air changes per hour; c) Discharge end fire resistant door; d) Chute may be of masonry, R.C.C pipe, asbestos cement pipe or suitable non- corrosive material, preferably stainless steel. It should be rigid with smooth internal finish, high ductility and alkali/acid resistant properties {see also good practice [E-3(3)]}; e) For fire rating, reference should be made to relevant clauses of Part F ‘Fire and Life Safety’ of this NBCS; f) Fire sprinklers shall be provided inside chute; g) Vent shall be installed at roof level to remove foul smell and gases generated; h) Chute should discharge to trolley directly; j) Necessary automation of the system may be planned to avoid malfunction by manual operation; and k) All care shall be taken for ensuring accessibility to the chute for persons with disabilities. The opening of the chute shall not be higher than 700 mm and there shall be a clear space of minimum 1 500 mm × 1 500 mm in front of the chute opening to gain easy access even for persons using wheelchairs. There may be high colour contrast provided around the chute opening to make it easy to identify it. The flooring in front of the chute opening may be texturally highly different from the rest of the floor.

## 32. `NBC_F_4_4_2_4_1_EXIT_DOOR_WIDTH` — Minimum exit doorway clear width (>= 1.0 m; >= 2.0 m for Assembly)
- **Clause:** `4.4.2.4.1(b)` (SP 7 page `2774`)
- **Parameter:** `exit_door_min_width_m` (`m`, `data_source=model`)
- **Comparison:** `>=` `1.0`
- **Applies When:** `{"occupancies_not": ["Assembly"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.1` (p. 2774):** a) Every exit doorway should open into an enclosed stairway or a horizontal exit of a corridor or passageway providing continuous and protected means of egress (see Fig. 11 on unaccepted arrangement of doors in a stair). b) No exit doorway should be less than 1 000 mm in width. Door width in exits should also meet requirement of level components given in Table 3 except assembly buildings, where door width should be not less than 2 000 mm (see Fig. 12). Doorways should be not less than 2 000 mm in height. c) Exit doorways should be operable from the side which they serve, without the use of a key. d) Mirrors should not be placed on exit doors and in exits, to avoid confusion regarding the direction of exit. e) Revolving doors can be accepted as a component in a means of egress where the following requirements are fully complied with: 1) Doors should be capable of collapsing to a book fold position with parallel egress paths, of width not less than 1 000 mm. 2) Doors should not be located within 3 m of the foot or top of stairs or escalators. A dispersal area should be provided between the stairs or escalators and the doors. 3) Each revolving door should be provided with a hinged door in the same wall within 3 m thereof, with same exiting capacity. 4) Each revolving door should be considered as capable of exiting only 50 persons. f) All fire rated doors and assembly should be provided with certificate and labels prominently indicating the manufacturer's identification, door details covering door type, serial/batch number, month and year of manufacture, fire resistance rating, etc. The doors and assembly should be certified with all prescribed hardware such as hinges, locks, panic bars, door closers, and door viewers. g) Access controlled doors — Access controlled doors and electromagnetic doors should fall under this category. These should meet the following requirements: 1) Doors should have fire rating as per the requirements at the location of installation; 2) Activation of the building automatic sprinkler or fire detection system, if provided, should automatically unlock the doors in the direction of egress, and the doors should remain unlocked until the automatic sprinkler system or fire-alarm system has been manually reset; 3) Loss of power to the part of the access control system that locks the doors should automatically unlock the doors in the direction of egress; 4) A manual release device should be provided in the readily accessible vicinity of the egress door with a signage 'PUSH TO EXIT' and when the same is operated, it should result in direct interruption of power to the lock, independent of the access control system electronics. h) Turnstiles — Turnstiles or similar devices that restrict travel to one direction or are used to collect fares or admission charges should not be placed so as to obstruct any required means of egress unless door openings of required width are available within 3 m thereof. Turnstiles or such similar devices should also be disengaged through automatic or manual intervention to allow egress in the direction of exit. j) Doors in folding partition should not be treated as approved means of egress. [Table: see page image] [Figure: see page image]

## 33. `NBC_F_4_4_2_4_1_EXIT_DOOR_WIDTH_ASSEMBLY` — Minimum exit doorway clear width for Assembly buildings (>= 2.0 m)
- **Clause:** `4.4.2.4.1(b)` (SP 7 page `2774`)
- **Parameter:** `exit_door_min_width_m` (`m`, `data_source=model`)
- **Comparison:** `>=` `2.0`
- **Applies When:** `{"occupancies": ["Assembly"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.1` (p. 2774):** a) Every exit doorway should open into an enclosed stairway or a horizontal exit of a corridor or passageway providing continuous and protected means of egress (see Fig. 11 on unaccepted arrangement of doors in a stair). b) No exit doorway should be less than 1 000 mm in width. Door width in exits should also meet requirement of level components given in Table 3 except assembly buildings, where door width should be not less than 2 000 mm (see Fig. 12). Doorways should be not less than 2 000 mm in height. c) Exit doorways should be operable from the side which they serve, without the use of a key. d) Mirrors should not be placed on exit doors and in exits, to avoid confusion regarding the direction of exit. e) Revolving doors can be accepted as a component in a means of egress where the following requirements are fully complied with: 1) Doors should be capable of collapsing to a book fold position with parallel egress paths, of width not less than 1 000 mm. 2) Doors should not be located within 3 m of the foot or top of stairs or escalators. A dispersal area should be provided between the stairs or escalators and the doors. 3) Each revolving door should be provided with a hinged door in the same wall within 3 m thereof, with same exiting capacity. 4) Each revolving door should be considered as capable of exiting only 50 persons. f) All fire rated doors and assembly should be provided with certificate and labels prominently indicating the manufacturer's identification, door details covering door type, serial/batch number, month and year of manufacture, fire resistance rating, etc. The doors and assembly should be certified with all prescribed hardware such as hinges, locks, panic bars, door closers, and door viewers. g) Access controlled doors — Access controlled doors and electromagnetic doors should fall under this category. These should meet the following requirements: 1) Doors should have fire rating as per the requirements at the location of installation; 2) Activation of the building automatic sprinkler or fire detection system, if provided, should automatically unlock the doors in the direction of egress, and the doors should remain unlocked until the automatic sprinkler system or fire-alarm system has been manually reset; 3) Loss of power to the part of the access control system that locks the doors should automatically unlock the doors in the direction of egress; 4) A manual release device should be provided in the readily accessible vicinity of the egress door with a signage 'PUSH TO EXIT' and when the same is operated, it should result in direct interruption of power to the lock, independent of the access control system electronics. h) Turnstiles — Turnstiles or similar devices that restrict travel to one direction or are used to collect fares or admission charges should not be placed so as to obstruct any required means of egress unless door openings of required width are available within 3 m thereof. Turnstiles or such similar devices should also be disengaged through automatic or manual intervention to allow egress in the direction of exit. j) Doors in folding partition should not be treated as approved means of egress. [Table: see page image] [Figure: see page image]

## 34. `NBC_F_4_4_2_4_1_EXIT_DOOR_HEIGHT` — Minimum fire exit doorway clear height (>= 2.0 m)
- **Clause:** `4.4.2.4.1(b) & 4.2.11` (SP 7 page `2774`)
- **Parameter:** `exit_door_min_height_m` (`m`, `data_source=model`)
- **Comparison:** `>=` `2.0`
- **Applies When:** `{}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.1` (p. 2774):** a) Every exit doorway should open into an enclosed stairway or a horizontal exit of a corridor or passageway providing continuous and protected means of egress (see Fig. 11 on unaccepted arrangement of doors in a stair). b) No exit doorway should be less than 1 000 mm in width. Door width in exits should also meet requirement of level components given in Table 3 except assembly buildings, where door width should be not less than 2 000 mm (see Fig. 12). Doorways should be not less than 2 000 mm in height. c) Exit doorways should be operable from the side which they serve, without the use of a key. d) Mirrors should not be placed on exit doors and in exits, to avoid confusion regarding the direction of exit. e) Revolving doors can be accepted as a component in a means of egress where the following requirements are fully complied with: 1) Doors should be capable of collapsing to a book fold position with parallel egress paths, of width not less than 1 000 mm. 2) Doors should not be located within 3 m of the foot or top of stairs or escalators. A dispersal area should be provided between the stairs or escalators and the doors. 3) Each revolving door should be provided with a hinged door in the same wall within 3 m thereof, with same exiting capacity. 4) Each revolving door should be considered as capable of exiting only 50 persons. f) All fire rated doors and assembly should be provided with certificate and labels prominently indicating the manufacturer's identification, door details covering door type, serial/batch number, month and year of manufacture, fire resistance rating, etc. The doors and assembly should be certified with all prescribed hardware such as hinges, locks, panic bars, door closers, and door viewers. g) Access controlled doors — Access controlled doors and electromagnetic doors should fall under this category. These should meet the following requirements: 1) Doors should have fire rating as per the requirements at the location of installation; 2) Activation of the building automatic sprinkler or fire detection system, if provided, should automatically unlock the doors in the direction of egress, and the doors should remain unlocked until the automatic sprinkler system or fire-alarm system has been manually reset; 3) Loss of power to the part of the access control system that locks the doors should automatically unlock the doors in the direction of egress; 4) A manual release device should be provided in the readily accessible vicinity of the egress door with a signage 'PUSH TO EXIT' and when the same is operated, it should result in direct interruption of power to the lock, independent of the access control system electronics. h) Turnstiles — Turnstiles or similar devices that restrict travel to one direction or are used to collect fares or admission charges should not be placed so as to obstruct any required means of egress unless door openings of required width are available within 3 m thereof. Turnstiles or such similar devices should also be disengaged through automatic or manual intervention to allow egress in the direction of exit. j) Doors in folding partition should not be treated as approved means of egress. [Table: see page image] [Figure: see page image]
  - **`4.2.11` (p. 2767):** Unless otherwise specified, all the fire exits and exit passageways to exit discharge should have a clear ceiling height of at least 2.4 m. However, the height of fire exit door should be at least 2.0 m (see Fig. 8).

## 35. `NBC_F_4_2_9_EXIT_DOOR_SWING` — Fire exit doors swing outward in direction of exit (non-sliding/non-overhead)
- **Clause:** `4.2.9` (SP 7 page `2766`)
- **Parameter:** `exit_door_swing_outward` (`bool`, `data_source=input`)
- **Comparison:** `==` `1`
- **Applies When:** `{}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.9` (p. 2766):** Doors in fire exits should open in the direction of exit. In case of assembly buildings (Group D) and institutional buildings (Group C-1), exit door should not open immediately upon a flight of stair and all such entries to the stair should be through a landing, so that such doors do not impede movement of people descending from a higher floor when fully opened (see Fig. 7A). While for other occupancies, such doors should not reduce the pathway in the landing by more than half the width of such staircase (see Fig. 7B). Over- head or sliding doors should not be installed.
  - **`4.2.9` (p. 2229):** The shape and size of a passenger lift car bears a distinct relation to its efficiency in traffic handling. A study of the most suitable proportions for passenger lifts reveals that the width of the lift well entrance is the basic element in the determination of the best proportions. In other words, the width of the car is determined by the width of the entrance and the depth of the car is regulated by the loading per square metre permissible under this standard. Centre opening doors are the most practicable and the most efficient entrance units for passenger lifts. Given the same door speed, the centre opening is much faster than the side opening type. For passenger lifts, wider cars are preferred as the ingress and egress efficiency is higher. For service/freight/stretcher lifts deeper cars are preferred, so as to easily carry the stretcher/goods. While sizing the hoist-ways, the possible construction inaccuracies have to be considered. Further, where high speeds lifts are being considered the hoist-ways need to be designed to address the impact of the wind tunnel effect. [Table: see page image]

## 36. `NBC_F_4_2_11_EXIT_PASSAGE_HEADROOM` — Fire exits and exit passageways minimum clear ceiling height (>= 2.4 m)
- **Clause:** `4.2.11` (SP 7 page `2767`)
- **Parameter:** `exit_passage_clear_height_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `2.4`
- **Applies When:** `{}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.11` (p. 2767):** Unless otherwise specified, all the fire exits and exit passageways to exit discharge should have a clear ceiling height of at least 2.4 m. However, the height of fire exit door should be at least 2.0 m (see Fig. 8).

## 37. `NBC_F_4_4_2_1_EXIT_COUNT_MIN_2` — Minimum 2 independent fire exits (high-rise, Business, or floor area >= 500 sqm)
- **Clause:** `4.4.2.1, 6.1.1.1(d) & 6.5.1` (SP 7 page `2771`)
- **Parameter:** `exit_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `2`
- **Applies When:** `{"requires_two_exits": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.1` (p. 2771):** The minimum required number of exits in a building should be determined based on occupant load (see Table 2) and width required per person (see Table 3) as appropriate to the type of exit for respective occupancies, subject to complying with maximum travel distance requirement (see Table 4).
  - **`4.4.2.1` (p. 619):** For structural Group A and Group B species, culms shall be segregated in steps of 10 mm of mean outer diameter as follows: 100 mm < Diameter ≤ 130 mm a) Special grade A : b) Special grade B : 70 mm < Diameter ≤ 100 mm c) Grade I : 50 mm < Diameter ≤ 70 mm d) Grade II : 30 mm < Diameter ≤ 50 mm e) Grade III : Diameter < 30 mm For structural Group C species culms shall be segregated in steps of 20 mm of mean outer diameter as follows: a) Grade I : 80 mm < Diameter < 100 mm b) Grade II : 60 mm < Diameter < 80 mm c) Grade III : Diameter < 60 mm
  - **`6.1.1.1` (p. 2840):** a) All locking devices, which would impede or prohibit exit, such as chain type bolts, limited opening sliding type locks and burglar locks, which are not disengaged easily by quick- releasing catches, should be prohibited. b) All bathroom door locks or fasteners should be designed to permit the opening of the locked or closed door from the outside in an emergency without the use of a special key. c) No lodging or rooming house should have its sole means of egress pass through any non-residential occupancy in the same building. d) Rooming and lodging houses having floor area of 500 m2 on any one or more floors should have access to minimum two separate means of exits, at least one of which should be so arranged as to have direct exit discharge.
  - **`6.5.1` (p. 2847):** Not less than two exits should be provided for every floor, including basements occupied for office purposes or uses incidental thereto.
  - **`6.5.1` (p. 2388):** The electrical installations shall be in accordance with Part D ‘Building Services, Section 2 Electrical and Allied Installations’ of this NBCS and good practice [D-5B (2)].

## 38. `NBC_F_4_4_2_1_EXIT_COUNT_LOWRISE_SMALL` — Minimum exterior exit provision for low-rise small buildings (>= 1 exit)
- **Clause:** `4.4.2.1` (SP 7 page `2771`)
- **Parameter:** `exit_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `1`
- **Applies When:** `{"requires_two_exits": false}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.1` (p. 2771):** The minimum required number of exits in a building should be determined based on occupant load (see Table 2) and width required per person (see Table 3) as appropriate to the type of exit for respective occupancies, subject to complying with maximum travel distance requirement (see Table 4).
  - **`4.4.2.1` (p. 619):** For structural Group A and Group B species, culms shall be segregated in steps of 10 mm of mean outer diameter as follows: 100 mm < Diameter ≤ 130 mm a) Special grade A : b) Special grade B : 70 mm < Diameter ≤ 100 mm c) Grade I : 50 mm < Diameter ≤ 70 mm d) Grade II : 30 mm < Diameter ≤ 50 mm e) Grade III : Diameter < 30 mm For structural Group C species culms shall be segregated in steps of 20 mm of mean outer diameter as follows: a) Grade I : 80 mm < Diameter < 100 mm b) Grade II : 60 mm < Diameter < 80 mm c) Grade III : Diameter < 60 mm

## 39. `NBC_F_4_4_2_4_2_CORRIDOR_WIDTH` — Minimum exit corridor clear width (>= Table 3 capacity width, min 1.0 m)
- **Clause:** `4.4.2.4.2(a)` (SP 7 page `2777`)
- **Parameter:** `corridor_width_m` (`m`, `data_source=model`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"occupancies_not": ["Assembly", "Mercantile"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.2` (p. 2777):** a) Corridors and passageways should be of width not less than the calculated aggregate width of exit doorways leading from them in the direction of travel to the exit (see Table 3 and Table 4); and b) In the case of buildings where there is a central corridor, which is part of exit access, the doors of rooms (except for rooms having assembly occupancy) should open inwards to permit smooth flow of traffic in the corridor.
- **Lookup Table (`data/tables/part_f_table_3_capacity_factors.json`, `mode=corridor_capacity_width_m`, `verified=False`):**
```json
[
  {
    "sl_no": "i)",
    "occupancy_group": "A",
    "occupancy_label": "Residential (Group A)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "ii)",
    "occupancy_group": "B",
    "occupancy_label": "Educational (Group B)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "iii)",
    "occupancy_group": "C",
    "occupancy_label": "Institutional (Group C)",
    "stairways_mm_per_person": 15.0,
    "level_and_ramps_mm_per_person": 13.0
  },
  {
    "sl_no": "iv)",
    "occupancy_group": "D",
    "occupancy_label": "Assembly (Group D)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "v)",
    "occupancy_group": "E",
    "occupancy_label": "Business (Group E)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "vi)",
    "occupancy_group": "F",
    "occupancy_label": "Mercantile (Group F)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "vii)",
    "occupancy_group": "G",
    "occupancy_label": "Industrial (Group G)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "viii)",
    "occupancy_group": "H",
    "occupancy_label": "Storage (Group H)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "ix)",
    "occupancy_group": "J",
    "occupancy_label": "Hazardous (Group J)",
    "stairways_mm_per_person": 18.0,
    "level_and_ramps_mm_per_person": 10.0
  }
]
```

## 40. `NBC_F_6_4_2_2_CORRIDOR_WIDTH_MALL_ASM` — Minimum exit passageway clear width for Assembly / Mercantile (>= 2.0 m)
- **Clause:** `6.4.2.2(c)` (SP 7 page `2846`)
- **Parameter:** `corridor_width_m` (`m`, `data_source=model`)
- **Comparison:** `>=` `2.0`
- **Applies When:** `{"occupancies": ["Assembly", "Mercantile"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`6.4.2.2` (p. 2846):** The following additional requirements should be applicable: a) Assembly occupancies of theatres, cinema halls and multiplexes should be so located in the mall building that their exits will be separate and lead the occupant directly to exit discharge. b) The common path of travel should be 30 m. The maximum dead end of corridor distance should not exceed 6 m. c) The minimum width of an exit passageway should be 2.0 m. d) Where wheeled carts or buggies are used by customers, adequate provision should be made for the transit and parking of such carts to minimize the possibility that they might obstruct means of egress. Any other storage or hindrances causing obstruction in exits should be avoided. e) Car parking facilities should comply with Annex G. Car parking areas at upper levels adjacent to shops, food courts or multiplex should be separated by 120 min fire rated construction and building elements; f) 50 percent lifts in common areas in the mal-like occupancies should be with features and requirement of fireman’s lift. g) The manual call points should be break glass and not pull stations. h) Photoluminescent markings should be done along the width and length of treads in all enclosed exits staircases. Exit directional arrow on the wall (in the direction of egress) should be 175 mm × 50 mm in size. j) Refuge area to be provided on the floor at or immediately above 18 m should be not less than 10 percent of gross area of floor. Next refuge area to be at/on the floor immediately above 24 m. The refuge area should be 10 percent of the respective floor, which may be divided into two or more separate refuge areas at each of the respective floors, with each being not less than 100 m2. Refuge area should also meet all the requirements of life safety as per 4. k) When refuge spaces are resorted to, every floor should be provided with space for 20 percent of the respective occupants of that floor.
  - **`6.4.2.2` (p. 1424):** The following are the products in the scope of this Section that may be used for fire resistance provided they meet the requirements of accepted standard [C-8(18)]: a) Wired fire resistant glass; b) Glass-ceramic fire resistant glass; c) Borosilicate fire resistant glass; d) Thermally super toughened soda lime silicate fire resistant glass; e) Laminated fire resistant glass; f) Intumescent interlayer laminated fire resistant glass; g) Gel-filled fire resistant glass; and h) Low-E coated fire resistant glass.

## 41. `NBC_F_4_4_2_2_TRAVEL_DISTANCE` — Maximum travel distance to nearest fire exit (Table 4)
- **Clause:** `4.4.2.2(a)` (SP 7 page `2772`)
- **Parameter:** `max_travel_distance_m` (`m`, `data_source=input`)
- **Comparison:** `<=` `(from table_lookup)`
- **Applies When:** `{}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.2` (p. 2772):** a) Fire exits should be so located that the travel distance on the floor should not exceed the distance given in Table 4. b) Travel distance should be measured from the most remote point within a storey or a mezzanine floor along the natural and unobstructed path of horizontal or vertical egress travel to the door of a fire exit. c) The dead-end corridor length in exit access should not exceed 6 m for educational, institutional and assembly occupancies. For other occupancies, the same should not exceed 15 m (see Fig. 9). d) Fire exits should be placed as remote from each other as possible and should be arranged to provide direct access in separate directions from any point in the area served (see Fig. 10).
  - **`4.4.2.2` (p. 619):** The minimum length of culms shall be preferably 4.5 m for facilitating close fittings at joints, etc.
- **Lookup Table (`data/tables/part_f_table_4_travel_distance.json`, `mode=max_travel_distance_m`, `verified=False`):**
```json
[
  {
    "sl_no": "i)",
    "occupancy_group": "A",
    "occupancy_label": "Residential (Group A)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 60.0,
    "type_3_4_m": 22.5
  },
  {
    "sl_no": "ii)",
    "occupancy_group": "B",
    "occupancy_label": "Educational (Group B)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 45.0,
    "type_3_4_m": 22.5
  },
  {
    "sl_no": "iii)",
    "occupancy_group": "C",
    "occupancy_label": "Institutional (Group C)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 45.0,
    "type_3_4_m": 22.5
  },
  {
    "sl_no": "iv)",
    "occupancy_group": "D",
    "occupancy_label": "Assembly (Group D)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 45.0,
    "type_3_4_m": 30.0
  },
  {
    "sl_no": "v)(a)",
    "occupancy_group": "E",
    "occupancy_label": "Business (including admin area of Datacentre)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 60.0,
    "type_3_4_m": 30.0
  },
  {
    "sl_no": "v)(b)",
    "occupancy_group": "E_DC",
    "occupancy_label": "Datacentre building",
    "type_1_2_unsprinklered_m": null,
    "type_1_2_sprinklered_m": 60.0,
    "type_3_4_m": null
  },
  {
    "sl_no": "vi)",
    "occupancy_group": "F",
    "occupancy_label": "Mercantile (Group F)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 45.0,
    "type_3_4_m": 30.0
  },
  {
    "sl_no": "vii)(a)",
    "occupancy_group": "G1_G2",
    "occupancy_label": "Industrial G-1, G-2",
    "type_1_2_unsprinklered_m": 45.0,
    "type_1_2_sprinklered_m": 60.0,
    "type_3_4_m": null
  },
  {
    "sl_no": "vii)(b)",
    "occupancy_group": "G3",
    "occupancy_label": "Industrial G-3",
    "type_1_2_unsprinklered_m": 22.5,
    "type_1_2_sprinklered_m": 45.0,
    "type_3_4_m": null
  },
  {
    "sl_no": "viii)",
    "occupancy_group": "H",
    "occupancy_label": "Storage (Group H)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 90.0,
    "type_3_4_m": null
  },
  {
    "sl_no": "ix)",
    "occupancy_group": "J",
    "occupancy_label": "Hazardous (Group J)",
    "type_1_2_unsprinklered_m": 22.5,
    "type_1_2_sprinklered_m": 30.0,
    "type_3_4_m": null
  }
]
```

## 42. `NBC_F_4_4_2_2_DEAD_END_CORRIDOR` — Maximum dead-end corridor length (<= 6 m Edu/Inst/Asm; <= 15 m others)
- **Clause:** `4.4.2.2(c)` (SP 7 page `2772`)
- **Parameter:** `dead_end_length_m` (`m`, `data_source=input`)
- **Comparison:** `<=` `(from table_lookup)`
- **Applies When:** `{}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.2` (p. 2772):** a) Fire exits should be so located that the travel distance on the floor should not exceed the distance given in Table 4. b) Travel distance should be measured from the most remote point within a storey or a mezzanine floor along the natural and unobstructed path of horizontal or vertical egress travel to the door of a fire exit. c) The dead-end corridor length in exit access should not exceed 6 m for educational, institutional and assembly occupancies. For other occupancies, the same should not exceed 15 m (see Fig. 9). d) Fire exits should be placed as remote from each other as possible and should be arranged to provide direct access in separate directions from any point in the area served (see Fig. 10).
  - **`4.4.2.2` (p. 619):** The minimum length of culms shall be preferably 4.5 m for facilitating close fittings at joints, etc.
- **Lookup Mode (inline in `evaluator.rs`):** `{"mode": "dead_end_corridor_m"}`

## 43. `NBC_F_TABLE4_NOTE1_COMMON_PATH` — Maximum common path of travel (<= 50% of Table 4 travel distance; <= 30 m Inst/Asm)
- **Clause:** `Table 4 Note 1, 6.3.2(a) & 6.4.2.2(b)` (SP 7 page `2776`)
- **Parameter:** `common_path_length_m` (`m`, `data_source=input`)
- **Comparison:** `<=` `(from table_lookup)`
- **Applies When:** `{}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`6.3.2` (p. 2841):** a) The common path of travel should be up to 30 m. The maximum dead end of corridor distance should not exceed 6 m; b) Principle of progressive horizontal evacuation is of paramount consideration for hospital patients particularly those lacking self-preservation. This calls for moving occupants from a fire affected area to an adjoining area at the same level through a fire resistant wall, to protect them from the immediate dangers of fire and smoke (see Fig. 18); [Figure: see page image] c) Progressive horizontal evacuation operates on the basis of evacuation from compartment to compartment and on use of adjacent compartments as temporary means of refuge. All compartments should be divided with self-closing (door closers) fire doors with electromagnetic hold open. A coordinator should be provided to sequence the closing of double leaf in case of emergency; d) Doors in fire resistant walls should be so installed that these may normally be kept in open position, but will close automatically. Corridor door openings should be not less than 2.0 m in width of double swing double leaf type door. A coordinator should be provided as above, for closing of double leaf in case of emergency; e) Exits and other features for penal and mental institutions, and custodial institutions should be the same as specified for hospitals [see 6.3.2 (g)], in so far as applicable. Reliable means should be provided to permit the prompt release of inmates from any locked section in case of fire or other emergency; f) All buildings or sections of buildings in penal and mental institution used for manufacturing, storage or office purposes should have exits in accordance with the provisions of this Part for those occupancies; g) For hospitals (Subdivision C-I), the following should also be complied with: 1) Compartmentation should meet the requirement as per 4.5.2. 2) Each compartment (see 4.5.3) should be able to accommodate, in addition to its own, the patients from adjoining compartment also considering 3.5 m2 per person. If patients are not bed-ridden, a factor of 0.6 m2 per person is recommended. This is towards achieving horizontal evacuation. 3) All critical patients incapable of self-preservation and those having physical impairment should preferably be housed within 45 m height. For hospitals exceeding 45 m in height, where such occupants are located above this level, the following non-exhaustive additional provisions should be complied with in consultation with local fire authorities: i) The general life safety and protection aspects and fire protection features, as in heights up to 45 m should be provided to the entire height, including progressive horizontal evacuation. ii) Further, the alternate floors (particularly those housing all such patients) should have refuge terraces (basically a covered area with place of safety directly exposed to atmosphere at least one side) of sufficient area (as prescribed by the local authorities) with provisions for medical gases to support patients on ventilators temporarily during evacuation during the staging/evacuation period, to ensure uninterrupted care. The refuge terraces should have: a) direct access to the fire-fighting shaft/fire tower, b) access through fire rated door having a minimum 2 h fire resistant rating, c) automatic sprinkler system, public announcement system, fire detection and alarm system, dedicated and separate shaft for medical gas pipelines, utility services and for electrical services, d) dedicated emergency power supply back up (UPS and DG), particularly for all life-saving equipment, and e) washroom facility within it or directly accessible. iii) A dedicated firefighting team should be available round the clock, and having relevant qualification, competence and necessary experience, as may be required by the competent authority. 4) Basement should not be used to store flammables or for pathological or other laboratories particularly those involving usage of inflammable chemicals. Medical health care services involving radiation facilities may be housed in the basements as per medical planning along with radiation therapy allied services like bunkers, SIM CT, brachytherapy, nuclear medicine, hot lab, patient hold and waiting area, consultant room, mould room, TPS room, subject to compliance of all requirements for fire safety. 5) Operation theatres, delivery rooms, intensive care units, recovery rooms, etc, that containing patients lacking self-preservation in case of emergencies should be fire/smoke separated (120 min minimum rating) from all the adjoining areas. 6) Aisles, corridors, ramps, etc, through which patients are moved, should have a minimum width of 2.4 m throughout. Aisles, corridors, and ramps in other areas not intended for the housing, treatment, or use of inpatients should be not less than 1.5 m in width. 7) All exits from hospital or infirmary sections should be not less than 2.0 m in width. 8) Minimum width of door of single or double occupancy patient room should be 1.25 m, while for the wards for 3 to 5 patient beds should be 1.50 m, to enable movement of patients. The minimum width of door for wards for more than 5 patient beds and for areas necessarily requiring patient evacuation on bed (such as ICU, recovery units, delivery rooms, etc), should have door width of 2.0 m. The width of 2.0 m may be reduced to minimum of 1.5 m where two such doors are provided in such areas. 9) Any sleeping accommodation or suite exceeding 100 m2 in area should have at least two doorways leading to the exit access corridors. 10) Exit access corridors from a compartment to another compartment should be divided at the compartment intersection by a fire door of 120 min fire rating in the fire compartment wall. 11) Rooms designated for laboratory and the like should not exceed 100 m2 in area, and if additional space is required, fire separation of 120 min should be provided. 12) A stretcher lift in a lift bank should also act as fireman's lift meeting the requirements of Part D 'Building Services, Section 5 Installation of Lifts, Escalators, Moving Walks and Power Driven Parking Systems, Subsection 5A Lifts' of this NBCS. h) Progressive evacuation strategy — See Fig. 19, in which, as an example, the exit calculations at two locations should be based on requirements of total occupancy for area (A, B and C) divided by 2 considering progressive evacuation strategy. [Figure: see page image]
  - **`6.3.2` (p. 1928):** Structural cooling is very versatile and shall be used to cool places like public utility areas, malls, hospitals, residential areas, office buildings, commercial spaces, educational institutes and many more applications to reduce air conditioner loads and provide comfort.
  - **`6.4.2.2` (p. 2846):** The following additional requirements should be applicable: a) Assembly occupancies of theatres, cinema halls and multiplexes should be so located in the mall building that their exits will be separate and lead the occupant directly to exit discharge. b) The common path of travel should be 30 m. The maximum dead end of corridor distance should not exceed 6 m. c) The minimum width of an exit passageway should be 2.0 m. d) Where wheeled carts or buggies are used by customers, adequate provision should be made for the transit and parking of such carts to minimize the possibility that they might obstruct means of egress. Any other storage or hindrances causing obstruction in exits should be avoided. e) Car parking facilities should comply with Annex G. Car parking areas at upper levels adjacent to shops, food courts or multiplex should be separated by 120 min fire rated construction and building elements; f) 50 percent lifts in common areas in the mal-like occupancies should be with features and requirement of fireman’s lift. g) The manual call points should be break glass and not pull stations. h) Photoluminescent markings should be done along the width and length of treads in all enclosed exits staircases. Exit directional arrow on the wall (in the direction of egress) should be 175 mm × 50 mm in size. j) Refuge area to be provided on the floor at or immediately above 18 m should be not less than 10 percent of gross area of floor. Next refuge area to be at/on the floor immediately above 24 m. The refuge area should be 10 percent of the respective floor, which may be divided into two or more separate refuge areas at each of the respective floors, with each being not less than 100 m2. Refuge area should also meet all the requirements of life safety as per 4. k) When refuge spaces are resorted to, every floor should be provided with space for 20 percent of the respective occupants of that floor.
  - **`6.4.2.2` (p. 1424):** The following are the products in the scope of this Section that may be used for fire resistance provided they meet the requirements of accepted standard [C-8(18)]: a) Wired fire resistant glass; b) Glass-ceramic fire resistant glass; c) Borosilicate fire resistant glass; d) Thermally super toughened soda lime silicate fire resistant glass; e) Laminated fire resistant glass; f) Intumescent interlayer laminated fire resistant glass; g) Gel-filled fire resistant glass; and h) Low-E coated fire resistant glass.
- **Lookup Table (`data/tables/part_f_table_4_travel_distance.json`, `mode=common_path_m`, `verified=False`):**
```json
[
  {
    "sl_no": "i)",
    "occupancy_group": "A",
    "occupancy_label": "Residential (Group A)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 60.0,
    "type_3_4_m": 22.5
  },
  {
    "sl_no": "ii)",
    "occupancy_group": "B",
    "occupancy_label": "Educational (Group B)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 45.0,
    "type_3_4_m": 22.5
  },
  {
    "sl_no": "iii)",
    "occupancy_group": "C",
    "occupancy_label": "Institutional (Group C)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 45.0,
    "type_3_4_m": 22.5
  },
  {
    "sl_no": "iv)",
    "occupancy_group": "D",
    "occupancy_label": "Assembly (Group D)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 45.0,
    "type_3_4_m": 30.0
  },
  {
    "sl_no": "v)(a)",
    "occupancy_group": "E",
    "occupancy_label": "Business (including admin area of Datacentre)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 60.0,
    "type_3_4_m": 30.0
  },
  {
    "sl_no": "v)(b)",
    "occupancy_group": "E_DC",
    "occupancy_label": "Datacentre building",
    "type_1_2_unsprinklered_m": null,
    "type_1_2_sprinklered_m": 60.0,
    "type_3_4_m": null
  },
  {
    "sl_no": "vi)",
    "occupancy_group": "F",
    "occupancy_label": "Mercantile (Group F)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 45.0,
    "type_3_4_m": 30.0
  },
  {
    "sl_no": "vii)(a)",
    "occupancy_group": "G1_G2",
    "occupancy_label": "Industrial G-1, G-2",
    "type_1_2_unsprinklered_m": 45.0,
    "type_1_2_sprinklered_m": 60.0,
    "type_3_4_m": null
  },
  {
    "sl_no": "vii)(b)",
    "occupancy_group": "G3",
    "occupancy_label": "Industrial G-3",
    "type_1_2_unsprinklered_m": 22.5,
    "type_1_2_sprinklered_m": 45.0,
    "type_3_4_m": null
  },
  {
    "sl_no": "viii)",
    "occupancy_group": "H",
    "occupancy_label": "Storage (Group H)",
    "type_1_2_unsprinklered_m": 30.0,
    "type_1_2_sprinklered_m": 90.0,
    "type_3_4_m": null
  },
  {
    "sl_no": "ix)",
    "occupancy_group": "J",
    "occupancy_label": "Hazardous (Group J)",
    "type_1_2_unsprinklered_m": 22.5,
    "type_1_2_sprinklered_m": 30.0,
    "type_3_4_m": null
  }
]
```

## 44. `NBC_F_4_4_2_4_3_1_STAIR_COUNT_HIGHRISE` — Minimum 2 staircases for high-rise (> 15 m) buildings
- **Clause:** `4.4.2.4.3.1 & 6.1` (SP 7 page `2777`)
- **Parameter:** `stair_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `2`
- **Applies When:** `{"min_height_gt_m": 15.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.1` (p. 2777):** The requirements of number of staircases should supplement the requirement of different occupancies in
  - **`6.1` (p. 2777):** to 6.9. All high rises and special buildings, as mentioned in 1.2, should have a minimum of two staircases. The actual number of staircases should comply with the requirement of 4.4.2.1. NOTE — These required fire exit staircases calculated as per the laid down provisions, are recommended to be free of FAR. All exit staircases should discharge, at the level of exit discharge, to the exit discharge, either, a) directly, or b) through an exit passageway, or c) through a large lobby. At least 50 percent of the staircases should discharge as per (a) and/or (b) above. For firefighting shafts, it is preferred to have the discharge through (a), or as an alternate through (b). Option (c) is not applicable for firefighting shafts. In case of residential buildings and educational buildings, firefighting shafts should discharge through (a) only. Each compartment should be planned with its access to the firefighting shaft. In buildings/floors having three or more compartments, there should be at least two firefighting shafts to serve the compartments. In buildings/floors having three or more compartments, there should be at least two firefighting shafts to serve the compartments. The minimum width of tread without nosing should be 250 mm for staircase of residential buildings. This should be minimum 300 mm for assembly, hotels, educational, institutional, business, and other buildings. The treads should be constructed and maintained in a manner to prevent slipping. The maximum height of riser should be 175 mm for staircase of one or two family dwelling residential buildings and 150 mm for other buildings. The number of risers in a flight is recommended as 12. However, considering the floor-to-floor height, there should not be more than 15 risers in a flight. The staircases may be internal staircases or external staircases.

## 45. `NBC_F_4_4_2_4_3_1_STAIR_COUNT_MULTISTOREY` — Minimum staircase provision for multi-storey low-rise buildings (>= 1)
- **Clause:** `4.4.2.4.3.1` (SP 7 page `2777`)
- **Parameter:** `stair_count` (`count`, `data_source=model`)
- **Comparison:** `>=` `1`
- **Applies When:** `{"min_storeys": 2, "max_height_m": 15.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.1` (p. 2777):** The requirements of number of staircases should supplement the requirement of different occupancies in

## 46. `NBC_F_4_4_2_4_3_2_STAIR_WIDTH_BY_OCC` — Minimum internal staircase clear width by occupancy (1.25 m Res; 1.50 m Edu/Bus/Merc; 2.00 m Inst/Asm)
- **Clause:** `4.4.2.4.3.2(e)` (SP 7 page `2778`)
- **Parameter:** `staircase_width_m` (`m`, `data_source=model`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"has_stairs": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.2` (p. 2778):** The internal staircases may be constructed with an external wall, or otherwise, and should comply with the following: a) Internal stairs should be constructed of non-combustible materials throughout, and should have fire resistant rating of minimum 120 min. b) A staircase should not be arranged round a lift shaft. c) Fire exits should not be used as a portion of a supply, return or exhaust air system serving adjoining areas. Any opening(s) should not be permitted in walls or in doors, separating fire exits from adjoining areas. d) No flue chimney, electromechanical equipment, air conditioning units, gas piping or electrical panels should be allowed in the stairway. e) Notwithstanding the detailed provision for exits in accordance with 4.2 and 4.3, the following minimum width should be provided for staircases for respective building typology: 1) Residential building (One or two family dwellings) : 1.00 m NOTE — For row housing with 2 storeys, the minimum width should be 0.75 m. 2) Residential building (A-I, A-II and A-III) : 1.25 m 3) Residential hotel building (A-IV and A-V) : 1.50 m 4) Assembly building : 2.00 m NOTE — The width of stairs may be accepted to be 1.50 m in case of assembly occupancy having less than 150 persons. 5) Educational building : 1.50 m 6) Institutional building : 2.00 m Maximum width of stairs in hospitals should be 2.00 m. 7) All other buildings : 1.50 m NOTE — Where staircase width is above 2.00 m, it is recommended to provide a central handrail. f) A handrail should be provided on one side of the staircase of width less than 1 500 mm, and on both sides of the staircase of width 1 500 mm and more. The projection of handrail(s) in the staircase width should not be more than 90 mm. g) Handrails may project inside the measured width by not more than 90 mm. h) The design of staircase should also take into account the following: 1) The minimum headroom in a passage under the landing of a staircase and under the staircase should be 2.2 m. 2) Access to fire sexit staircase should be through a fire door of a minimum 120 min fire resistance rating. 3) No living space, store or other fire risk should open directly into staircases. 4) The exit (including staircases) should be continuous from refuge floors or terrace level, as applicable, to the level of exit discharge. 5) No electrical shafts/air conditioning ducts or gas pipes, etc, should pass through or open in the staircases. 6) Lifts should not open in staircase (or in mid-landings). 7) No combustible material should be used for decoration/wall panelling in the staircase. 8) Beams/columns and other building features should not reduce the head room/width of the staircase. 9) The floor indication board, indicating the location/designated number of staircase, respective floor number and direction to exit discharge should be placed inside the staircase, on the wall nearest to the fire door. It should be of size not less than 300 mm × 200 mm (see Fig. 13). 10) Individual floors should be prominently indicated on the wall outside the staircase and facing it. 11) All staircase should terminate at the level of exit discharge. The access to the basement should be by a separate staircase. 12) Scissors type staircases (of type where intermingling of persons in the landing is possible or of type where both stairs use the common air space) should not be treated as part of exit.
- **Lookup Mode (inline in `evaluator.rs`):** `{"mode": "stair_min_width_by_occupancy_m"}`

## 47. `NBC_F_4_4_2_3_STAIR_CAPACITY_WIDTH` — Staircase width sufficient for floor occupant load (Tables 2 & 3)
- **Clause:** `4.4.2.3(c)` (SP 7 page `2772`)
- **Parameter:** `staircase_width_m` (`m`, `data_source=model`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"has_stairs": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.3` (p. 2772):** a) Exit capacity is the number of people that can pass through a stairway, and level components (door and corridor) and ramps. The total capacity of all the respective means of egress serving a floor should be sufficient to allow egress of the entire population of the floor. b) The unit of exit width, used to measure the capacity of any exit, is 500 mm. A clear width of 250 mm needs to be counted as an additional half unit. Clear widths less than 250 mm need not be counted for exit width. c) Width per person for stairways, and level components and ramps are to be determined using the capacity factors in accordance with Table 3. For example, if an exit doorway measures 1 000 mm in clear width its capacity factor being 6.5, it would be defined as providing exit capacity for 1 000/6.5 occupants, that is, 153 persons (say 150 persons) and number of such exit doorways can then be calculated depending on the occupant load. d) When calculating stairways, level components and ramps and other exit means, the capacity of the entire system should have to be based upon the minimum capacity available from any part of the system. The corridor, if so provided, should also to be planned with consideration of exit access adequacy for the number of occupants. Further, consider the situation of doors opening to an exit stairway. If the stairway provides an exit capacity of 150 persons, and the doors leading into the stairway provide an exit capacity of 153 persons, the overall exit system would be considered to provide the minimum exit capacity of only 150 persons afforded by the stairway. The exit planning will be limited by the most restrictive exit calculation under the means of egress. e) In the procedures for determining required egress capacity, the number of required means of egress is based on a floor-by-floor consideration, rather than the accumulation of the occupant loads of all the floors. However, the number of means of egress cannot decrease as an occupant proceeds along the egress path. [Figure: see page image] [Table: see page image]
- **Lookup Table (`data/tables/part_f_table_3_capacity_factors.json`, `mode=per_stair_capacity_width_m`, `verified=False`):**
```json
[
  {
    "sl_no": "i)",
    "occupancy_group": "A",
    "occupancy_label": "Residential (Group A)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "ii)",
    "occupancy_group": "B",
    "occupancy_label": "Educational (Group B)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "iii)",
    "occupancy_group": "C",
    "occupancy_label": "Institutional (Group C)",
    "stairways_mm_per_person": 15.0,
    "level_and_ramps_mm_per_person": 13.0
  },
  {
    "sl_no": "iv)",
    "occupancy_group": "D",
    "occupancy_label": "Assembly (Group D)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "v)",
    "occupancy_group": "E",
    "occupancy_label": "Business (Group E)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "vi)",
    "occupancy_group": "F",
    "occupancy_label": "Mercantile (Group F)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "vii)",
    "occupancy_group": "G",
    "occupancy_label": "Industrial (Group G)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "viii)",
    "occupancy_group": "H",
    "occupancy_label": "Storage (Group H)",
    "stairways_mm_per_person": 10.0,
    "level_and_ramps_mm_per_person": 6.5
  },
  {
    "sl_no": "ix)",
    "occupancy_group": "J",
    "occupancy_label": "Hazardous (Group J)",
    "stairways_mm_per_person": 18.0,
    "level_and_ramps_mm_per_person": 10.0
  }
]
```

## 48. `NBC_F_4_4_2_4_3_2_STAIR_LANDING_WIDTH` — Minimum staircase landing clear width (>= required stair width)
- **Clause:** `4.2.13 & 4.4.2.4.3.2(e)` (SP 7 page `2768`)
- **Parameter:** `stair_landing_width_m` (`m`, `data_source=model`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"has_stairs": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.13` (p. 2768):** The capacity of the means of egress required from any storey of the building should not be reduced along the path of egress travel until arrival to the exit discharge.
  - **`4.4.2.4.3.2` (p. 2778):** The internal staircases may be constructed with an external wall, or otherwise, and should comply with the following: a) Internal stairs should be constructed of non-combustible materials throughout, and should have fire resistant rating of minimum 120 min. b) A staircase should not be arranged round a lift shaft. c) Fire exits should not be used as a portion of a supply, return or exhaust air system serving adjoining areas. Any opening(s) should not be permitted in walls or in doors, separating fire exits from adjoining areas. d) No flue chimney, electromechanical equipment, air conditioning units, gas piping or electrical panels should be allowed in the stairway. e) Notwithstanding the detailed provision for exits in accordance with 4.2 and 4.3, the following minimum width should be provided for staircases for respective building typology: 1) Residential building (One or two family dwellings) : 1.00 m NOTE — For row housing with 2 storeys, the minimum width should be 0.75 m. 2) Residential building (A-I, A-II and A-III) : 1.25 m 3) Residential hotel building (A-IV and A-V) : 1.50 m 4) Assembly building : 2.00 m NOTE — The width of stairs may be accepted to be 1.50 m in case of assembly occupancy having less than 150 persons. 5) Educational building : 1.50 m 6) Institutional building : 2.00 m Maximum width of stairs in hospitals should be 2.00 m. 7) All other buildings : 1.50 m NOTE — Where staircase width is above 2.00 m, it is recommended to provide a central handrail. f) A handrail should be provided on one side of the staircase of width less than 1 500 mm, and on both sides of the staircase of width 1 500 mm and more. The projection of handrail(s) in the staircase width should not be more than 90 mm. g) Handrails may project inside the measured width by not more than 90 mm. h) The design of staircase should also take into account the following: 1) The minimum headroom in a passage under the landing of a staircase and under the staircase should be 2.2 m. 2) Access to fire sexit staircase should be through a fire door of a minimum 120 min fire resistance rating. 3) No living space, store or other fire risk should open directly into staircases. 4) The exit (including staircases) should be continuous from refuge floors or terrace level, as applicable, to the level of exit discharge. 5) No electrical shafts/air conditioning ducts or gas pipes, etc, should pass through or open in the staircases. 6) Lifts should not open in staircase (or in mid-landings). 7) No combustible material should be used for decoration/wall panelling in the staircase. 8) Beams/columns and other building features should not reduce the head room/width of the staircase. 9) The floor indication board, indicating the location/designated number of staircase, respective floor number and direction to exit discharge should be placed inside the staircase, on the wall nearest to the fire door. It should be of size not less than 300 mm × 200 mm (see Fig. 13). 10) Individual floors should be prominently indicated on the wall outside the staircase and facing it. 11) All staircase should terminate at the level of exit discharge. The access to the basement should be by a separate staircase. 12) Scissors type staircases (of type where intermingling of persons in the landing is possible or of type where both stairs use the common air space) should not be treated as part of exit.
- **Lookup Mode (inline in `evaluator.rs`):** `{"mode": "stair_min_width_by_occupancy_m"}`

## 49. `NBC_F_4_4_2_4_3_2_STAIR_HEADROOM` — Minimum clear headroom under staircase and landings (>= 2.2 m)
- **Clause:** `4.4.2.4.3.2(h)(1)` (SP 7 page `2778`)
- **Parameter:** `stair_headroom_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `2.2`
- **Applies When:** `{"has_stairs": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.2` (p. 2778):** The internal staircases may be constructed with an external wall, or otherwise, and should comply with the following: a) Internal stairs should be constructed of non-combustible materials throughout, and should have fire resistant rating of minimum 120 min. b) A staircase should not be arranged round a lift shaft. c) Fire exits should not be used as a portion of a supply, return or exhaust air system serving adjoining areas. Any opening(s) should not be permitted in walls or in doors, separating fire exits from adjoining areas. d) No flue chimney, electromechanical equipment, air conditioning units, gas piping or electrical panels should be allowed in the stairway. e) Notwithstanding the detailed provision for exits in accordance with 4.2 and 4.3, the following minimum width should be provided for staircases for respective building typology: 1) Residential building (One or two family dwellings) : 1.00 m NOTE — For row housing with 2 storeys, the minimum width should be 0.75 m. 2) Residential building (A-I, A-II and A-III) : 1.25 m 3) Residential hotel building (A-IV and A-V) : 1.50 m 4) Assembly building : 2.00 m NOTE — The width of stairs may be accepted to be 1.50 m in case of assembly occupancy having less than 150 persons. 5) Educational building : 1.50 m 6) Institutional building : 2.00 m Maximum width of stairs in hospitals should be 2.00 m. 7) All other buildings : 1.50 m NOTE — Where staircase width is above 2.00 m, it is recommended to provide a central handrail. f) A handrail should be provided on one side of the staircase of width less than 1 500 mm, and on both sides of the staircase of width 1 500 mm and more. The projection of handrail(s) in the staircase width should not be more than 90 mm. g) Handrails may project inside the measured width by not more than 90 mm. h) The design of staircase should also take into account the following: 1) The minimum headroom in a passage under the landing of a staircase and under the staircase should be 2.2 m. 2) Access to fire sexit staircase should be through a fire door of a minimum 120 min fire resistance rating. 3) No living space, store or other fire risk should open directly into staircases. 4) The exit (including staircases) should be continuous from refuge floors or terrace level, as applicable, to the level of exit discharge. 5) No electrical shafts/air conditioning ducts or gas pipes, etc, should pass through or open in the staircases. 6) Lifts should not open in staircase (or in mid-landings). 7) No combustible material should be used for decoration/wall panelling in the staircase. 8) Beams/columns and other building features should not reduce the head room/width of the staircase. 9) The floor indication board, indicating the location/designated number of staircase, respective floor number and direction to exit discharge should be placed inside the staircase, on the wall nearest to the fire door. It should be of size not less than 300 mm × 200 mm (see Fig. 13). 10) Individual floors should be prominently indicated on the wall outside the staircase and facing it. 11) All staircase should terminate at the level of exit discharge. The access to the basement should be by a separate staircase. 12) Scissors type staircases (of type where intermingling of persons in the landing is possible or of type where both stairs use the common air space) should not be treated as part of exit.

## 50. `NBC_F_4_4_2_4_3_2_STAIR_FIRE_RATING` — Internal staircase construction & enclosure fire rating (>= 120 min)
- **Clause:** `4.4.2.4.3.2(a) & 3.4.1` (SP 7 page `2778`)
- **Parameter:** `stair_fire_rating_min` (`min`, `data_source=input`)
- **Comparison:** `>=` `120`
- **Applies When:** `{"has_stairs": true, "min_storeys": 2}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.2` (p. 2778):** The internal staircases may be constructed with an external wall, or otherwise, and should comply with the following: a) Internal stairs should be constructed of non-combustible materials throughout, and should have fire resistant rating of minimum 120 min. b) A staircase should not be arranged round a lift shaft. c) Fire exits should not be used as a portion of a supply, return or exhaust air system serving adjoining areas. Any opening(s) should not be permitted in walls or in doors, separating fire exits from adjoining areas. d) No flue chimney, electromechanical equipment, air conditioning units, gas piping or electrical panels should be allowed in the stairway. e) Notwithstanding the detailed provision for exits in accordance with 4.2 and 4.3, the following minimum width should be provided for staircases for respective building typology: 1) Residential building (One or two family dwellings) : 1.00 m NOTE — For row housing with 2 storeys, the minimum width should be 0.75 m. 2) Residential building (A-I, A-II and A-III) : 1.25 m 3) Residential hotel building (A-IV and A-V) : 1.50 m 4) Assembly building : 2.00 m NOTE — The width of stairs may be accepted to be 1.50 m in case of assembly occupancy having less than 150 persons. 5) Educational building : 1.50 m 6) Institutional building : 2.00 m Maximum width of stairs in hospitals should be 2.00 m. 7) All other buildings : 1.50 m NOTE — Where staircase width is above 2.00 m, it is recommended to provide a central handrail. f) A handrail should be provided on one side of the staircase of width less than 1 500 mm, and on both sides of the staircase of width 1 500 mm and more. The projection of handrail(s) in the staircase width should not be more than 90 mm. g) Handrails may project inside the measured width by not more than 90 mm. h) The design of staircase should also take into account the following: 1) The minimum headroom in a passage under the landing of a staircase and under the staircase should be 2.2 m. 2) Access to fire sexit staircase should be through a fire door of a minimum 120 min fire resistance rating. 3) No living space, store or other fire risk should open directly into staircases. 4) The exit (including staircases) should be continuous from refuge floors or terrace level, as applicable, to the level of exit discharge. 5) No electrical shafts/air conditioning ducts or gas pipes, etc, should pass through or open in the staircases. 6) Lifts should not open in staircase (or in mid-landings). 7) No combustible material should be used for decoration/wall panelling in the staircase. 8) Beams/columns and other building features should not reduce the head room/width of the staircase. 9) The floor indication board, indicating the location/designated number of staircase, respective floor number and direction to exit discharge should be placed inside the staircase, on the wall nearest to the fire door. It should be of size not less than 300 mm × 200 mm (see Fig. 13). 10) Individual floors should be prominently indicated on the wall outside the staircase and facing it. 11) All staircase should terminate at the level of exit discharge. The access to the basement should be by a separate staircase. 12) Scissors type staircases (of type where intermingling of persons in the landing is possible or of type where both stairs use the common air space) should not be treated as part of exit.
  - **`3.4.1` (p. 2753):** The design of any building and the type of materials used in its construction are important factors in making the building resistant to a complete burn-out and in preventing the rapid spread of fire, smoke, or fumes, which may otherwise contribute to the loss of lives and property. The fire resistance of a building or its structural and non-structural elements is expressed in minutes against a specified fire load which is expressed in kcal/m2, and against a certain intensity of fire. The fire-resistance test for structural element should be done in accordance with accepted standards [F(2)]. For the purpose of this Part, the types of construction according to fire resistance should be classified into four categories, namely, Type 1 Construction, Type 2 Construction, Type 3 Construction and Type 4 Construction. The minimum fire resistance ratings of structural and non-structural members for various types of construction is given in Table 1. Non-combustible materials should be used for construction of buildings, and the internal walls of staircase enclosures should be of brick work or reinforced concrete or any other material of construction with minimum of 120 min rating. The walls for the chimney should be of Type 1 or Type 2 Construction depending on whether the flue gas temperature is above 200 °C or less, respectively.
  - **`3.4.1` (p. 2483):** The horizontal cabling is the portion of the telecommunications cabling system that extends from the work area telecommunications outlet/connector to the horizontal cross-connect in the telecommunications room (TR). The horizontal cabling includes horizontal cables, telecommunications outlet/connectors in the work area, mechanical terminations, and patch cords or jumpers located in the telecommunications room, and may include multi-user telecommunications outlet assemblies and consolidation points.

## 51. `NBC_F_4_4_2_4_3_4_HANDRAIL_HEIGHT` — Stair and ramp handrail height range (1.00 m to 1.20 m)
- **Clause:** `4.4.2.4.3.4(h) & 4.4.2.4.3.5(k)` (SP 7 page `2779`)
- **Parameter:** `handrail_height_m` (`m`, `data_source=model`)
- **Comparison:** `between` `[1.0, 1.2]`
- **Applies When:** `{"has_stairs": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.4` (p. 2779):** The external staircases are the staircases provided on the external wall/facade, and should comply with the following: a) External stairs should always be kept in sound and usable condition; b) All external stairs should be directly connected to the ground; c) Entrance to the external stairs should be separate and remote from the internal staircase; d) Where an external staircase is provided, it should be ensured that the use of it at the time of fire is not prejudiced by smoke and flame from openings (for example, windows, doors) in the external face of the building. Care should be taken to ensure that no external wall or window opening opens on to or close to an external stair. If such openings exists within 3 m from an external staircase, they should be protected with fire rated doors/window assemblies with rating of at least 60 min (see Fig. 14); e) The external stairs should be constructed of non-combustible materials, and any doorway leading to it should have minimum 120 min fire resistance; f) No external staircase, should be inclined at an angle greater than 45° from the horizontal; g) External stairs should have straight flight not less than 1 500 mm wide; h) Handrails, to be provided on both sides, should be of a height not less than 1 000 mm and not exceeding 1 200 mm. There should be provisions of balusters with maximum gap of 150 mm; and j) The use of spiral staircase should be limited to low occupant load and to a building not exceeding 9 m in height. A spiral staircase should be not less than 1 500 mm in diameter and should be designed to give adequate headroom.
  - **`4.4.2.4.3.5` (p. 2779):** a) Ramps should comply with all the applicable requirements for staircases regarding enclosure, capacity (see also Table 3) and limiting dimensions, except where specified in 6.1 to 6.9 for special uses and occupancies; b) The slope of a ramp should not exceed 1 in 12 (8 percent); c) Ramp(s) should be surfaced with approved slip resistant materials that are securely attached. No perforations are permissible on ramp floors; d) Any changes in travel direction in ramp should be preceded by landings of minimum 1.5 m × 1.5 m size; e) Ramps and intermediate landings should continue with no decrease in width along the direction of egress travel; f) Outside ramps and landings should be designed to minimize water accumulation on their surfaces; g) Ramps should have landings located at the top, at the bottom, and at doors opening onto the ramp; h) Every landing should be not less than 1 500 mm long in the direction of travel; j) Where the ramp is not part of an accessible route, the ramp landings should not be required to exceed 1 250 mm in the direction of travel, provided that the ramp has a straight run; and k) Handrails should be provided on all ramps on both sides (see 4.4.2.4.3.4). NOTE — Above requirements are not applicable to basement car parking ramps. The ramps should, in addition, comply with the requirements given in good practice [F(31)]. [Figure: see page image]

## 52. `NBC_F_4_4_2_4_3_4_EXT_STAIR_WIDTH` — External fire staircase minimum clear flight width (>= 1.50 m)
- **Clause:** `4.4.2.4.3.4(g)` (SP 7 page `2779`)
- **Parameter:** `external_stair_width_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `1.5`
- **Applies When:** `{"has_external_stair": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.4` (p. 2779):** The external staircases are the staircases provided on the external wall/facade, and should comply with the following: a) External stairs should always be kept in sound and usable condition; b) All external stairs should be directly connected to the ground; c) Entrance to the external stairs should be separate and remote from the internal staircase; d) Where an external staircase is provided, it should be ensured that the use of it at the time of fire is not prejudiced by smoke and flame from openings (for example, windows, doors) in the external face of the building. Care should be taken to ensure that no external wall or window opening opens on to or close to an external stair. If such openings exists within 3 m from an external staircase, they should be protected with fire rated doors/window assemblies with rating of at least 60 min (see Fig. 14); e) The external stairs should be constructed of non-combustible materials, and any doorway leading to it should have minimum 120 min fire resistance; f) No external staircase, should be inclined at an angle greater than 45° from the horizontal; g) External stairs should have straight flight not less than 1 500 mm wide; h) Handrails, to be provided on both sides, should be of a height not less than 1 000 mm and not exceeding 1 200 mm. There should be provisions of balusters with maximum gap of 150 mm; and j) The use of spiral staircase should be limited to low occupant load and to a building not exceeding 9 m in height. A spiral staircase should be not less than 1 500 mm in diameter and should be designed to give adequate headroom.

## 53. `NBC_F_4_4_2_4_3_4_EXT_STAIR_SEPARATION` — External staircase distance from unprotected wall openings (>= 3.0 m)
- **Clause:** `4.4.2.4.3.4(d)` (SP 7 page `2779`)
- **Parameter:** `external_stair_opening_sep_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `3.0`
- **Applies When:** `{"has_external_stair": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.4` (p. 2779):** The external staircases are the staircases provided on the external wall/facade, and should comply with the following: a) External stairs should always be kept in sound and usable condition; b) All external stairs should be directly connected to the ground; c) Entrance to the external stairs should be separate and remote from the internal staircase; d) Where an external staircase is provided, it should be ensured that the use of it at the time of fire is not prejudiced by smoke and flame from openings (for example, windows, doors) in the external face of the building. Care should be taken to ensure that no external wall or window opening opens on to or close to an external stair. If such openings exists within 3 m from an external staircase, they should be protected with fire rated doors/window assemblies with rating of at least 60 min (see Fig. 14); e) The external stairs should be constructed of non-combustible materials, and any doorway leading to it should have minimum 120 min fire resistance; f) No external staircase, should be inclined at an angle greater than 45° from the horizontal; g) External stairs should have straight flight not less than 1 500 mm wide; h) Handrails, to be provided on both sides, should be of a height not less than 1 000 mm and not exceeding 1 200 mm. There should be provisions of balusters with maximum gap of 150 mm; and j) The use of spiral staircase should be limited to low occupant load and to a building not exceeding 9 m in height. A spiral staircase should be not less than 1 500 mm in diameter and should be designed to give adequate headroom.

## 54. `NBC_F_4_4_2_4_3_5_EXIT_RAMP_SLOPE` — Exit ramp maximum slope (<= 8.0% / 1 in 12)
- **Clause:** `4.4.2.4.3.5(b)` (SP 7 page `2779`)
- **Parameter:** `exit_ramp_max_slope_pct` (`%`, `data_source=input`)
- **Comparison:** `<=` `8.33`
- **Applies When:** `{"has_exit_ramp": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.5` (p. 2779):** a) Ramps should comply with all the applicable requirements for staircases regarding enclosure, capacity (see also Table 3) and limiting dimensions, except where specified in 6.1 to 6.9 for special uses and occupancies; b) The slope of a ramp should not exceed 1 in 12 (8 percent); c) Ramp(s) should be surfaced with approved slip resistant materials that are securely attached. No perforations are permissible on ramp floors; d) Any changes in travel direction in ramp should be preceded by landings of minimum 1.5 m × 1.5 m size; e) Ramps and intermediate landings should continue with no decrease in width along the direction of egress travel; f) Outside ramps and landings should be designed to minimize water accumulation on their surfaces; g) Ramps should have landings located at the top, at the bottom, and at doors opening onto the ramp; h) Every landing should be not less than 1 500 mm long in the direction of travel; j) Where the ramp is not part of an accessible route, the ramp landings should not be required to exceed 1 250 mm in the direction of travel, provided that the ramp has a straight run; and k) Handrails should be provided on all ramps on both sides (see 4.4.2.4.3.4). NOTE — Above requirements are not applicable to basement car parking ramps. The ramps should, in addition, comply with the requirements given in good practice [F(31)]. [Figure: see page image]

## 55. `NBC_F_4_4_2_4_3_5_RAMP_LANDING` — Exit ramp minimum landing length (>= 1.50 m)
- **Clause:** `4.4.2.4.3.5(d),(h)` (SP 7 page `2779`)
- **Parameter:** `ramp_landing_length_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `1.5`
- **Applies When:** `{"has_exit_ramp": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.5` (p. 2779):** a) Ramps should comply with all the applicable requirements for staircases regarding enclosure, capacity (see also Table 3) and limiting dimensions, except where specified in 6.1 to 6.9 for special uses and occupancies; b) The slope of a ramp should not exceed 1 in 12 (8 percent); c) Ramp(s) should be surfaced with approved slip resistant materials that are securely attached. No perforations are permissible on ramp floors; d) Any changes in travel direction in ramp should be preceded by landings of minimum 1.5 m × 1.5 m size; e) Ramps and intermediate landings should continue with no decrease in width along the direction of egress travel; f) Outside ramps and landings should be designed to minimize water accumulation on their surfaces; g) Ramps should have landings located at the top, at the bottom, and at doors opening onto the ramp; h) Every landing should be not less than 1 500 mm long in the direction of travel; j) Where the ramp is not part of an accessible route, the ramp landings should not be required to exceed 1 250 mm in the direction of travel, provided that the ramp has a straight run; and k) Handrails should be provided on all ramps on both sides (see 4.4.2.4.3.4). NOTE — Above requirements are not applicable to basement car parking ramps. The ramps should, in addition, comply with the requirements given in good practice [F(31)]. [Figure: see page image]

## 56. `NBC_F_4_5_3_COMPARTMENT_AREA` — Maximum floor fire compartment area (Table 6)
- **Clause:** `4.5.3` (SP 7 page `2784`)
- **Parameter:** `max_compartment_area_sqm` (`sqm`, `data_source=model`)
- **Comparison:** `<=` `(from table_lookup)`
- **Applies When:** `{"table_6_applies": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.5.3` (p. 2784):** Floor(s) should be compartmented with area as given in Table 6. The maximum size of the compartment is suggested as follows. However, State/Local Authorities may prescribe their own requirements based on their risk assessment and other fire safety provisions. [Table: see page image]
- **Lookup Table (`data/tables/part_f_table_6_compartmentation.json`, `mode=max_compartment_area_sqm`, `verified=False`):**
```json
[
  {
    "sl_no": "i)",
    "building_category": "Enclosed basement vehicle parking (all occupancies)",
    "max_area_unsprinklered_m2": 750,
    "max_area_sprinklered_m2": 5000,
    "barrier_type": "E (or B Type-2 limited to driveway <= 9 m)"
  },
  {
    "sl_no": "ii)",
    "building_category": "Basements other than car parking",
    "max_area_unsprinklered_m2": 750,
    "max_area_sprinklered_m2": 2000,
    "barrier_type": "A/D"
  },
  {
    "sl_no": "iii)",
    "building_category": "Hospitals and nursing homes with beds/sleeping patients",
    "max_area_unsprinklered_m2": 750,
    "max_area_sprinklered_m2": 2000,
    "barrier_type": "A, B (Type-3 only), D"
  },
  {
    "sl_no": "iv)",
    "building_category": "Custody and care (children, convalescents, aged)",
    "max_area_unsprinklered_m2": 750,
    "max_area_sprinklered_m2": 1500,
    "barrier_type": "A, B (Type-3 only), D"
  },
  {
    "sl_no": "v)",
    "building_category": "Mercantile buildings (shops, departmental stores, markets)",
    "max_area_unsprinklered_m2": 750,
    "max_area_sprinklered_m2": "Not essential",
    "barrier_type": "A, B (Type-2 only), D"
  },
  {
    "sl_no": "vi)",
    "building_category": "Assembly buildings with/without atriums",
    "max_area_unsprinklered_m2": 1500,
    "max_area_sprinklered_m2": "Not essential",
    "barrier_type": "A, B (Type-2 only), D"
  },
  {
    "sl_no": "vii)",
    "building_category": "Business occupancy",
    "max_area_unsprinklered_m2": 750,
    "max_area_sprinklered_m2": 3000,
    "barrier_type": "A, B, C (Type-1), D"
  },
  {
    "sl_no": "viii)",
    "building_category": "Datacentre buildings",
    "max_area_unsprinklered_m2": "See Note 1",
    "max_area_sprinklered_m2": 2000,
    "barrier_type": "A, C (Type-2), D"
  },
  {
    "sl_no": "ix)",
    "building_category": "Hotel building with or without dining facilities",
    "max_area_unsprinklered_m2": 750,
    "max_area_sprinklered_m2": 3000,
    "barrier_type": "A, C (Type-1), D"
  },
  {
    "sl_no": "x)",
    "building_category": "Industrial buildings < 6.7 m height",
    "max_area_unsprinklered_m2": 1500,
    "max_area_sprinklered_m2": 10000,
    "barrier_type": "A, E"
  },
  {
    "sl_no": "xi)",
    "building_category": "Hazardous or high hazard buildings",
    "max_area_unsprinklered_m2": "See Note 1",
    "max_area_sprinklered_m2": 500,
    "barrier_type": "A"
  },
  {
    "sl_no": "xii)",
    "building_category": "Buildings with atrium with smoke management system",
    "max_area_unsprinklered_m2": "See Note 1",
    "max_area_sprinklered_m2": "Not required",
    "barrier_type": "Subject to Annex E"
  },
  {
    "sl_no": "xiii)",
    "building_category": "Warehouses < 5.0 m height",
    "max_area_unsprinklered_m2": "See Note 1",
    "max_area_sprinklered_m2": 5000,
    "barrier_type": "See good practice [F(142)]"
  }
]
```

## 57. `NBC_F_4_2_7_STAIR_LOBBY_FIRE_DOOR_RATING` — Exit stairwell and pressurized lift lobby fire door rating (>= 120 min)
- **Clause:** `4.2.7 & 4.4.2.4.3.2(h)(2)` (SP 7 page `2766`)
- **Parameter:** `stair_fire_door_rating_min` (`min`, `data_source=input`)
- **Comparison:** `>=` `120`
- **Applies When:** `{"min_height_gt_m": 15.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.7` (p. 2766):** For non-naturally ventilated areas (that is, pressurized areas), fire doors with 120 min fire resistance rating should be provided and particularly at the entrance to lift lobby and stair well where a 'funnel or flue effect' may be created, inducing an upward spread of fire, to prevent spread of fire and smoke.
  - **`4.2.7` (p. 2228):** Determination of car capacity depends on the required quality and quantity of service. A larger car, while improving the handling capacity might adversely impact the quality of service.
  - **`4.4.2.4.3.2` (p. 2778):** The internal staircases may be constructed with an external wall, or otherwise, and should comply with the following: a) Internal stairs should be constructed of non-combustible materials throughout, and should have fire resistant rating of minimum 120 min. b) A staircase should not be arranged round a lift shaft. c) Fire exits should not be used as a portion of a supply, return or exhaust air system serving adjoining areas. Any opening(s) should not be permitted in walls or in doors, separating fire exits from adjoining areas. d) No flue chimney, electromechanical equipment, air conditioning units, gas piping or electrical panels should be allowed in the stairway. e) Notwithstanding the detailed provision for exits in accordance with 4.2 and 4.3, the following minimum width should be provided for staircases for respective building typology: 1) Residential building (One or two family dwellings) : 1.00 m NOTE — For row housing with 2 storeys, the minimum width should be 0.75 m. 2) Residential building (A-I, A-II and A-III) : 1.25 m 3) Residential hotel building (A-IV and A-V) : 1.50 m 4) Assembly building : 2.00 m NOTE — The width of stairs may be accepted to be 1.50 m in case of assembly occupancy having less than 150 persons. 5) Educational building : 1.50 m 6) Institutional building : 2.00 m Maximum width of stairs in hospitals should be 2.00 m. 7) All other buildings : 1.50 m NOTE — Where staircase width is above 2.00 m, it is recommended to provide a central handrail. f) A handrail should be provided on one side of the staircase of width less than 1 500 mm, and on both sides of the staircase of width 1 500 mm and more. The projection of handrail(s) in the staircase width should not be more than 90 mm. g) Handrails may project inside the measured width by not more than 90 mm. h) The design of staircase should also take into account the following: 1) The minimum headroom in a passage under the landing of a staircase and under the staircase should be 2.2 m. 2) Access to fire sexit staircase should be through a fire door of a minimum 120 min fire resistance rating. 3) No living space, store or other fire risk should open directly into staircases. 4) The exit (including staircases) should be continuous from refuge floors or terrace level, as applicable, to the level of exit discharge. 5) No electrical shafts/air conditioning ducts or gas pipes, etc, should pass through or open in the staircases. 6) Lifts should not open in staircase (or in mid-landings). 7) No combustible material should be used for decoration/wall panelling in the staircase. 8) Beams/columns and other building features should not reduce the head room/width of the staircase. 9) The floor indication board, indicating the location/designated number of staircase, respective floor number and direction to exit discharge should be placed inside the staircase, on the wall nearest to the fire door. It should be of size not less than 300 mm × 200 mm (see Fig. 13). 10) Individual floors should be prominently indicated on the wall outside the staircase and facing it. 11) All staircase should terminate at the level of exit discharge. The access to the basement should be by a separate staircase. 12) Scissors type staircases (of type where intermingling of persons in the landing is possible or of type where both stairs use the common air space) should not be treated as part of exit.

## 58. `NBC_F_4_6_1_CORRIDOR_FIRE_DOOR_RATING` — Sleeping / patient exit access corridor self-closing fire door rating (>= 30 min)
- **Clause:** `4.6.1` (SP 7 page `2786`)
- **Parameter:** `corridor_fire_door_rating_min` (`min`, `data_source=input`)
- **Comparison:** `>=` `30`
- **Applies When:** `{"occupancies": ["Institutional"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.6.1` (p. 2786):** Corridors in exit access (exit access corridor) are created for meeting the requirement of use, privacy, and layout in various occupancies. These are most often noted in hospitality, health care occupancies and sleeping accommodations. Exit access corridors of guest rooms and indoor patient department/areas having patients lacking self-preservation and for sleeping accommodations such as service apartments, custodial, penal, and mental institutions, etc, should be provided with 60 min fire resistant wall and 30 min self-closing fire doors along with all fire stop sealing of penetrations. Smoke exhaust system having make-up air and exhaust air system or alternatively pressurization system with supply air system for these exit access corridors should be required. Smoke exhaust system having make-up air and exhaust air system should also be required for theatres/auditoria. Such smoke exhaust system should also be required for large lobbies and which have exit through staircase leading to exit discharge. This would enable eased exit of people through smoke-controlled area to exit discharge. All exit passageway (from exit-to-exit discharge) should be pressurized or naturally ventilated. The mechanical pressurization system should be automatic in action with manual controls in addition. All such exit passageway should be maintained with integrity for safe means of egress and evacuation. Doors provided in such exit passageway should be fire rated doors of 120 min rating. Smoke exhaust system where provided, for above areas and occupancies should have a minimum of 12 air changes per hour smoke exhaust mechanism. Pressurization system where provided, should have a minimum pressure differential of 25-30 Pa in relationship to other areas. The smoke exhaust fans in the mechanical ventilation system should be fire rated, that is, 250 °C for 120 min. For naturally cross-ventilated corridors or corridors with operable windows, such smoke exhaust system or pressurization system will not be required.

## 59. `NBC_F_3_5_4_4_SERVICE_SHAFT_FIRE_RATING` — Service ducts/shafts enclosure and inspection door fire rating (>= 120 min)
- **Clause:** `3.5.4.4` (SP 7 page `2756`)
- **Parameter:** `service_shaft_fire_rating_min` (`min`, `data_source=input`)
- **Comparison:** `>=` `120`
- **Applies When:** `{"min_storeys": 2}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`3.5.4.4` (p. 2756):** Openings in walls or floors which are necessary to be provided to allow passages of all building services like cables, electrical wirings, telephone cables, plumbing pipes, etc, should be protected by enclosure in the form of ducts/shafts having a fire resistance not less than 120 min. The inspection door for electrical shafts/ducts should be not less than 120 min, with 30 min insulation. Further, medium, and low voltage wiring running in shafts/ducts, should either be armoured type or run through metal conduits. The space between the electrical cables/conduits and the walls/slabs should be filled in by a fire stop material {see accepted standard [F(34)]} having fire resistance rating of not less than 120 min. This should exclude requirement of fire stop sealing for low voltage services shaft. For plumbing shafts in the core of the building, with shaft door opening inside the building, the shafts should have inspection doors having fire resistance rating not less than 30 min. For plumbing shafts doors which open in wet areas or in naturally ventilated areas or on external wall of the building, the shafts may not require doors having any specified fire rating. NOTE — In the case of buildings where it is necessary to lower or lift heavy machinery or goods from one floor to the other, it may be necessary to provide larger openings in the floor. Such openings should be provided with removable covers which should have the same strength and fire resistance as the floor.

## 60. `NBC_F_3_5_7_3_4_DUCTWORK_FIRE_RATING` — HVAC / service ductwork minimum fire resistance rating within compartment (>= 30 min)
- **Clause:** `3.5.7.3.4` (SP 7 page `2763`)
- **Parameter:** `duct_fire_rating_min` (`min`, `data_source=input`)
- **Comparison:** `>=` `30`
- **Applies When:** `{"occupancies_not": ["Residential"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`3.5.7.3.4` (p. 2763):** material in substantial gauge should be in accordance with good practice [F(9)]. If such duct crosses adjacent compartment/floor and not having fire dampers in such compartment/floor, it would require fire resistance duct work rating of 120 min. The requirements of support of the duct should meet its functional time requirement as above.

## 61. `NBC_F_4_2_19_2_BASEMENT_EXITS` — Minimum independent fire exits from basement (>= 2)
- **Clause:** `4.2.19.2` (SP 7 page `2768`)
- **Parameter:** `basement_exit_count` (`count`, `data_source=input`)
- **Comparison:** `>=` `2`
- **Applies When:** `{"min_basements": 1}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.19.2` (p. 2768):** The fire exits in a basement should be sufficient to provide for the capacity of the basement occupancy as determined in accordance with 4.4.2.1. In no case should there be fewer than two independent basement exits.

## 62. `NBC_F_4_2_19_5_BASEMENT_CLEAR_HEIGHT` — Basement minimum clear ceiling height (>= 3.4 m)
- **Clause:** `4.2.19.5` (SP 7 page `2769`)
- **Parameter:** `basement_clear_height_m` (`m`, `data_source=model`)
- **Comparison:** `>=` `3.4`
- **Applies When:** `{"min_basements": 1}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.19.5` (p. 2769):** fire/smoke. Impulse or duct ventilation system needs to be designed to ensure removal of hot gases and smoke from each compartment to achieve reasonable visibility and heat reduction for firefighting operations.

## 63. `NBC_F_4_2_19_4_BASEMENT_FIRE_DOOR` — Car-parking basement approach fire door rating (>= 120 min)
- **Clause:** `4.2.19.4` (SP 7 page `2769`)
- **Parameter:** `basement_fire_door_rating_min` (`min`, `data_source=input`)
- **Comparison:** `>=` `120`
- **Applies When:** `{"min_basements": 1}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.19.4` (p. 2769):** Where a basement is used for car parking and also there is direct approach from any occupancy above to the basement, door openings leading to the basement should be protected with fire doors with 120 min fire resistance rating, except for exit discharge doors from the basements.

## 64. `NBC_F_4_6_2_BASEMENT_SMOKE_VENT` — Basement smoke ventilation area (>= 2.5% of floor area, or 12 ACPH mechanical)
- **Clause:** `4.6.2(b)` (SP 7 page `2787`)
- **Parameter:** `basement_vent_area_pct` (`%`, `data_source=input`)
- **Comparison:** `>=` `2.5`
- **Applies When:** `{"min_basements": 1}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.6.2` (p. 2787):** a) Each basement should be separately ventilated; b) Vents with cross-sectional area (aggregate) not less than 2.5 percent of the floor area spread evenly round the perimeter of the basement should be provided in the form of grilles, or breakable stall board lights or pavement lights or by way of shafts. Alternatively, a system of mechanical ventilation system may be provided. Mechanical ventilation system should be designed to permit 12 air changes per hour (ACPH) in case of fire or distress call. However, for normal operation, air changes schedule should be as given in Part D 'Building Services, Section 3 Air conditioning, Heating and Mechanical Ventilation' of this NBCS. In case of single basement, fresh-air may be considered from ramp and perimeter opening to achieve 12 ACPH ventilation requirement. c) In multi-level basements, independent air intake and smoke exhaust shafts (masonry or reinforced concrete) for respective basement levels and compartments therein should be planned with its make-up air and exhaust air fans located on the respective level and in the respective compartment. Alternatively, in multi-level basements, common intake masonry (or reinforced cement concrete) shaft may serve respective compartments aligned at all basement levels. Similarly, common smoke exhaust/outlet masonry (or reinforced cement concrete) shafts may also be planned to serve such compartments at all basement levels. All supply air and exhaust air fans on respective levels should be installed in fire resisting room of 120 min. Exhaust fans at the respective levels should be provided with back draft damper connection to the common smoke exhaust shaft ensuring complete isolation and compartmentation of floor isolation to eliminate spread of fire and smoke to the other compartments/floors. d) Due consideration should be taken for ensuring proper drainage of such shafts to avoid insanitation condition. Inlets and extracts may be terminated at ground level with stall board or pavement lights as before. Stall board and pavement lights should be in positions easily accessible to the fire brigade and clearly marked 'AIR INLET' or 'SMOKE OUTLET' with an indication of area served at or near the opening. e) Smoke from any fire in the basement should not obstruct any fire exit serving the ground and upper floors of the building. f) The smoke exhaust fans in the mechanical ventilation system should be fire rated, that is, 250 °C for 120 min. g) The smoke ventilation of the basement car parking areas should be through provision of supply and exhaust air ducts duly installed with its supports and connected to supply air and exhaust fans. Alternatively, a system of impulse fans (jet fans) may be used for meeting the requirement of smoke ventilation complying with the following: 1) Structural aspects of beams and other down stands/services should be taken care of in the planning and provision of the jet fans. 2) Fans should be fire rated, that is, 250 °C for 120 min. 3) Fans should be adequately supported to enable operations for the duration as above. 4) Power supply panels for the fans should be located in fire safe zone to ensure continuity of power supply. 5) Power supply cabling should meet circuit integrity requirement in accordance with accepted standard [F(13)]. The smoke extraction system should operate on actuation of flow switch actuation of sprinkler system. In addition, a local and/or remote 'manual start-stop control/switch' should be provided for operations by the fire fighters. Visual indication of the operation status of the fans should also be provided with the remote control. No system relating to smoke ventilation should be allowed to interface or cross the transformer area, electrical switchboard, electrical rooms or exits. Smoke exhaust system having make-up air and exhaust air system for areas other than car parking should be required for common areas and exit access corridor in basements/underground structures and should be completely separate and independent of car parking areas and other mechanical areas. Supply air should not be less than 5 m from any exhaust discharge openings. For specific details on smoke management using mechanical means, see Part D ‘Building Services, Section 3 Air Conditioning, Heating and Mechanical Ventilation’ of this NBCS.
  - **`4.6.2` (p. 2652):** Laying of pipes shall be done in accordance with good practice [E-2(20)].

## 65. `NBC_F_D_4_2_REFUGE_AREA` — Refuge area provision for buildings > 24 m height (>= 15 sqm or 0.3 sqm/person for 2 floors)
- **Clause:** `D-4.2(c)` (SP 7 page `2873`)
- **Parameter:** `refuge_area_sqm` (`sqm`, `data_source=input`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"min_height_gt_m": 24.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`D-4.2` (p. 2873):** a) Refuge spaces and refuge areas are provided for occupants staging requirements and also enabling assisted evacuation. The aspect of staging and refuge requirements should be planned in the building for people with disabilities and ailments, including specific assistance required for certain section of occupants based on their age and other challenges for self-evacuation. b) Refuge spaces should be achieved by adequate planning and consideration of space provided in the lift lobby of firefighting shaft, enabling the staging for such occupants and further assisted evacuation through fireman lift in the firefighting shaft. This should enable these occupants to be assisted evacuated by the lift and further to be brought to exit discharge through the well-planned evacuation strategy through exit passageway on the ground or level of exit discharge. Provision for such staging of the occupants should be minimum 12 m2 or 5 percent of calculated occupants of the floor (served by that firefighting shaft) with a refuge area space of 0.45 m² per person in the firefighting shaft lift lobby, whichever is higher. c) Alternate to refuge spaces, refuge areas should be provided in buildings of height more than 24 m. Refuge area provided should be planned to accommodate the occupants of two consecutive floors (this should consider occupants of the floor where refuge is provided and occupants of floor above) by considering area of 0.3 m2 per person for the calculated number of occupants and should include additionally to accommodate one wheelchair space of an area of 0.9 m2 for every 200 occupants and portion thereof, based on the occupant load served by the area of refuge or a minimum of 15 m2, whichever is higher, should be provided as under: 1) The refuge area should be provided on the periphery of the floor and open to air at least on one side protected with suitable railings. 2) Refuge area(s) should be provided at/or immediately above 24 m and thereafter at every 15 m or so. The above refuge area requirement for mall-like (mix of assembly, mercantile, cinema screen and restaurant) occupancy requirement should however be in accordance with 6.4.2.2. 3) A prominent sign bearing the words ‘REFUGE AREA’ should be installed at the entry of the refuge area, having height of letters of minimum 75 mm, and also containing information about the location of refuge areas on the floors above and below this floor. The same signage should also be conspicuously located within the refuge area. 4) Each refuge area should be ventilated and provided with first aid box, fire extinguishers, public address speaker, fire man talk back, and adequate emergency lighting as well as drinking water facility. 5) Refuge areas should be approachable from the space they serve by an accessible means of egress. 6) Refuge areas should connect to firefighting shaft (comprising fireman's lift, lobby and staircase) without having the occupants requiring to return to the building spaces through which travel to the area of refuge occurred. 7) The refuge area should always be kept clear. No storage of combustible products and materials, electrical and mechanical equipment, etc should be allowed in such areas. 8) Refuge area should be provided with adequate drainage facility to maintain efficient storm water disposal. 9) Entire refuge area should be provided with sprinklers. 10) Where there is a difference in level between connected areas for horizontal exits, ramps of slope not steeper than 1 in 12 should be provided (and steps should be avoided). NOTE — Refuge area provided in excess of the requirements should be counted towards FAR. High rise apartment buildings with apartments having balcony, need not be provided with refuge area; however, apartment buildings without balcony should provide refuge spaces or refuge areas as given above. When refuge areas are preferred over refuge spaces in apartment buildings of height above 60 m (and having balconies), the same should be provided around 60 m level and thereafter at levels around every 30 m. The refuge area should be an area equivalent to 0.3 m2 per person for accommodating occupants of two consecutive floors, where occupant load should be derived on basis of 12.5 m2 of gross floor area and additionally 0.9 m2 for accommodating wheelchair requirement or should be 15 m2, whichever is higher.
- **Lookup Table (`data/tables/part_f_table_2_occupant_load.json`, `mode=refuge_area_sqm`, `verified=False`):**
```json
[
  {
    "sl_no": "i)",
    "occupancy_group": "A",
    "sub_category": "Residential",
    "net_m2_per_person": 12.5,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "ii)",
    "occupancy_group": "B",
    "sub_category": "Educational",
    "net_m2_per_person": 3.0,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "iii)(a)",
    "occupancy_group": "C",
    "sub_category": "Nursing homes",
    "net_m2_per_person": null,
    "gross_m2_per_person": 12.0
  },
  {
    "sl_no": "iii)(b)",
    "occupancy_group": "C",
    "sub_category": "Clinic (daycare)",
    "net_m2_per_person": null,
    "gross_m2_per_person": 12.0
  },
  {
    "sl_no": "iii)(c)",
    "occupancy_group": "C",
    "sub_category": "Inpatient area in hospital",
    "net_m2_per_person": 11.0,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "iii)(d)",
    "occupancy_group": "C",
    "sub_category": "Outpatient area in hospital",
    "net_m2_per_person": 7.0,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "iv)(a)",
    "occupancy_group": "D",
    "sub_category": "Concentrated use without fixed seating",
    "net_m2_per_person": 0.65,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "iv)(b)",
    "occupancy_group": "D",
    "sub_category": "Less concentrated use without fixed seating",
    "net_m2_per_person": 1.4,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "iv)(d)",
    "occupancy_group": "D",
    "sub_category": "Dining areas and restaurants with seating and table",
    "net_m2_per_person": 1.8,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "iv)(e)",
    "occupancy_group": "D",
    "sub_category": "Gymnasium, sports room, library",
    "net_m2_per_person": 4.6,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "iv)(g)",
    "occupancy_group": "D",
    "sub_category": "Mall - Basement with sales floor",
    "net_m2_per_person": 2.1,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "iv)(h)",
    "occupancy_group": "D",
    "sub_category": "Mall - Street floor",
    "net_m2_per_person": 2.1,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "iv)(j)",
    "occupancy_group": "D",
    "sub_category": "Mall - Upper sales floor",
    "net_m2_per_person": 4.3,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "iv)(k)",
    "occupancy_group": "D",
    "sub_category": "Mall - Food court",
    "net_m2_per_person": null,
    "gross_m2_per_person": 1.8
  },
  {
    "sl_no": "v)(a)",
    "occupancy_group": "F",
    "sub_category": "Mercantile - Street floor and above",
    "net_m2_per_person": null,
    "gross_m2_per_person": 2.1
  },
  {
    "sl_no": "v)(b)",
    "occupancy_group": "F",
    "sub_category": "Mercantile - Below street floor",
    "net_m2_per_person": null,
    "gross_m2_per_person": 3.0
  },
  {
    "sl_no": "vi)",
    "occupancy_group": "E",
    "sub_category": "Business",
    "net_m2_per_person": 7.1,
    "gross_m2_per_person": null
  },
  {
    "sl_no": "vii)",
    "occupancy_group": "E",
    "sub_category": "Datacentres (overall)",
    "net_m2_per_person": null,
    "gross_m2_per_person": 20.0
  },
  {
    "sl_no": "vii)(a)",
    "occupancy_group": "E",
    "sub_category": "Datacentres - Admin areas",
    "net_m2_per_person": null,
    "gross_m2_per_person": 10.0
  },
  {
    "sl_no": "vii)(b)",
    "occupancy_group": "E",
    "sub_category": "Datacentres - Data hall / server / equipment",
    "net_m2_per_person": null,
    "gross_m2_per_person": 50.0
  },
  {
    "sl_no": "viii)(a)",
    "occupancy_group": "G",
    "sub_category": "Industrial - Low hazard (G-1)",
    "net_m2_per_person": null,
    "gross_m2_per_person": 20.0
  },
  {
    "sl_no": "viii)(b)",
    "occupancy_group": "G",
    "sub_category": "Industrial - Moderate hazard (G-2)",
    "net_m2_per_person": null,
    "gross_m2_per_person": 15.0
  },
  {
    "sl_no": "viii)(c)",
    "occupancy_group": "G",
    "sub_category": "Industrial - High hazard (G-3)",
    "net_m2_per_person": null,
    "gross_m2_per_person": 10.0
  },
  {
    "sl_no": "ix)",
    "occupancy_group": "H",
    "sub_category": "Storage",
    "net_m2_per_person": null,
    "gross_m2_per_person": 30.0
  },
  {
    "sl_no": "x)",
    "occupancy_group": "J",
    "sub_category": "Hazardous",
    "net_m2_per_person": null,
    "gross_m2_per_person": 10.0
  }
]
```

## 66. `NBC_F_5_1_2_1_FIRE_WATER_TANK` — Static firefighting water storage tank capacity (Tables 7A, 7K & 7M)
- **Clause:** `5.1.2.1 & 5.1.1(a)` (SP 7 page `2823`)
- **Parameter:** `fire_water_tank_litres` (`litres`, `data_source=input`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"requires_fire_water_tank": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`5.1.2.1` (p. 2823):** A satisfactory supply of water for the purpose of firefighting should always be available in the form of underground/terrace level static storage tank with capacity specified for each building with arrangements or replenishment. Water for the hydrant services should be stored in an easily accessible surface/underground lined reservoir or above ground tanks made of steel or concrete or masonry. The effective capacity of the reservoir above the top of the pump casing (flooded suction) for various types of occupancies should be as indicated in Table 7A to Table 7J. Water for firefighting should be stored in two or more interconnected compartments of equal size to facilitate cleaning and maintenance of the tanks without interrupting the water availability for firefighting. To prevent stagnation of water in the static water storage tank, the suction tank of the domestic water supply should be fed only through an overflow arrangement from the fire water storage tanks to maintain the level therein at the minimum specified capacity. Alternatively, domestic and fire water can be stored in two interconnected compartments as mentioned above. The suction inlet(s) for the domestic water pumps should be so located at an elevation that minimum water requirements for firefighting as stated in Table 7A to Table 7J will be always available for fire pumps. The static storage water supply required for the above-mentioned purpose should entirely be accessible to the fire engines of the local fire service. Sufficient number of manholes should be provided for inspection, repairs, insertion of suction hose, etc. As an alternative to the arrangement of manholes to allow access from the top, suitable arrangement to enable efficient access to the tank by the firemen from the adjoining fire pump room having direct access from the ground level, should be made. The underground fire water storage tank(s) should not be more than 7 m in depth from the level having fire brigade draw-out connection, while the draw-out connection should not be more than 5 m away from the tank wall. The covering slab and its supporting wall/supporting system should be able to withstand a total vehicular load of 45 tonnes (or higher as applicable) equally divided as a four-point load when the slab forms a part of fire apparatus pathway/driveway. The static water storage tank should be provided with a fire brigade collecting head with 4 number 63 mm diameter (2 number 63 mm diameter for pump with capacity 1 400 litre/min) instantaneous male inlets arranged in a valve box at a suitable point at street level. The same should be connected to the static tank by a suitable fixed galvanized iron pipe not less than 150 mm in diameter to discharge water into the tank when required at the rate of 2 250 litre/min if tank is in the basement or not approachable for the fire engines. Each of the static water storage tanks should also be provided with a fire brigade draw out collecting head with 63 mm diameter instantaneous male draw out arranged in a valve box at a suitable point at street level. This draw out should be connected to galvanized iron pipe of 100 mm diameter with foot valve arrangement in the tank. [Figure: see page image] [Table: see page image] [Figure: see page image] WIRING TO FAP [Figure: see page image] TO SPRINKLERS SYSTEM DRAIN VALVE TEST VALVE SIGHT GLASS UNION [Figure: see page image] TO EXTERNAL FIRE HYDRANT (EXTERNAL) [Figure: see page image] [Table: see page image]
  - **`5.1.2.1` (p. 2147):** As far as indoor noises are concerned, conversation of the occupants, footsteps, banging of doors, shifting of the furniture, operation of the cistern and water closet, playing of radio, television, music system, cooling and ventilation machinery, etc, contribute most of the noise emanating from an adjacent room or an adjacent building. Noise conditions vary from time to time and noise which may not be objectionable during the day may assume annoying proportions in the silence of the night when quiet conditions are essential.
  - **`5.1.1` (p. 2822):** All buildings depending upon the occupancy use and height should be protected by fire extinguishers, hose reels, wet riser, down-comer, yard hydrants, automatic sprinkler installation, deluge system, high/medium velocity water spray, foam, water mist systems, gaseous or dry powder system, manual/automatic fire alarm system, etc, in accordance with the provisions of various clauses given below, as applicable: a) These fire extinguishing equipment and their installation should be in accordance with accepted standards [F(17)]. The extinguishers should be mounted at a convenient height to enable its quick access and efficient use by all in the event of a fire incidence. The requirements of fire extinguishers/yard hydrant systems/wet riser/down-comer installation, etc, should be as specified in Table 7A to Table 7J. See also Table 7K and Table 7M for guidance, on base calculation for capacity of water storage tanks and fire pumps. The requirements regarding size of mains/risers should be as given in Table 8. The typical arrangements of down-comer and wet riser installations, as also the pumping system are shown in Fig. 15, Fig. 16 and Fig. 17. The wet riser should be designed for zonal distribution ensuring that unduly high pressures are not developed in risers and hose-pipes. b) First-aid firefighting appliances should be provided and installed in accordance with good practice [F(18)]. The firefighting equipment and accessories to be installed in buildings for use in firefighting should also be in accordance with the accepted standard [F(17)] and should be maintained periodically so as to ensure their perfect serviceability at all times. c) Valves in fixed firefighting installations should have supervisory switch with its signalling to fire alarm panel or to have chain(s), pad lock(s), label, and tamper-proof security tag(s) with serial number to prevent tampering/unauthorized operation. These valves should be kept in their intended ‘open’ position. d) In addition to wet riser or down-comer, first-aid hose reels should be installed in buildings (where required under Table 7A to Table 7J) on all the floors, in accordance with accepted standard [F(19)]. The first-aid hose reel should be connected directly to the riser/down-comer main and diameter of the hose reel should not be less than 19 mm. e) Wet risers should be interconnected at terrace level to form a ring and cut-off should be provided for each connection to enable repair/ maintenance without affecting rest of the system. f) Pressure at the hydraulically remote hydrant and at the highest hydrant should not be less than 3.5 bar. The pressure at the hydrants should however not exceed 7.0 bar, considering the safety of operators. It may be planned to provide orifice plates for landing valves to control pressure to desired limit especially at lower levels. This could also be achieved through other suitable means of pressure reducing devices such as pressure-controlled hydrant valves. g) Hydrants for firefighting and hose reels should be located in the lobby in firefighting shaft. Those hydrants planned to be provided near fire exit staircase on the floor should be within 5 m from fire exit door in exit access. Such hydrant cabinet may finish with doors to meet interior finishes with requirement of glass panel to provide visibility to the installations inside and inscribed with the word: ‘FIRE HOSE CABINET’ of letter size 75 mm in height and 12 mm in width. Such door of the fire hose cabinet need not be fire resistant rated. The location of such cabinets should be shown on floor plan and duly displayed in the landing of the respective fire exit staircase.
  - **`5.1.1` (p. 2236):** The guidelines laid down together with Fig. 2 will enable the preliminary scheme for the installation to be established. Figure 2 shows only some of the typical arrangements and variations are possible with respect to number of lifts and the layout of lifts especially when destination control system (DCS) is used instead of conventional group control system. [Figure: see page image] Although the recommended outline for the various classes of lifts enable the general planning details to be determined by the architect/engineer, these should be finally settled at the earliest possible stage by detailed investigation with the purchaser‘s representative reaching agreement with the lift manufacturer (where necessary) before an order is finally placed. This will enable a check to be made and information to be exchanged on vital matters such as: a) number, capacity, speed and disposition of the lifts necessary to give adequate lift service in the proposed building; b) provision of adequate access to the machine room; c) loads which the lift will impose on the building structure, and the holes to be left in the machine room floor and cut-outs for wall boxes for push-buttons and signals; d) necessity for and type of insulation to minimize the transmission of vibration and noise to other parts of the building; e) special requirements of local authorities and other requirements set out in the ”planning permit‘; f) need for the builder to maintain accuracy of building as to dimensions and in-plumb; g) periods of time required for preparation and approval of relevant drawings for manufacturing and the installation of the lift equipment; h) requirements for fixing guide brackets to the building structure; j) time at which electric power will be required before completion to allow for testing; k) requirements for electrical supply feeders, etc; m) requirements for scaffolding in the lift well and protection of the lift well prior to and during installation of equipment; and n) delivery and storage of equipment.
- **Lookup Table (`data/tables/part_f_table_7k_7m_fire_water_base.json`, `mode=fire_water_tank_litres`, `verified=False`):**
```json
[
  {
    "table": "7K",
    "level": "CL-1",
    "hazard": "Extra Low Hazard -1",
    "sprinkler_density_mm_min": 2.25,
    "sprinkler_area_m2": 84,
    "hose_flow_lpm": 50,
    "hose_streams": 2,
    "pump_capacity": "379 lpm x 1",
    "duration_min_range": [
      30,
      60
    ]
  },
  {
    "table": "7K",
    "level": "CL-2",
    "hazard": "Extra Low Hazard -2",
    "sprinkler_density_mm_min": 4.1,
    "sprinkler_area_m2": 140,
    "hose_flow_lpm": 170,
    "hose_streams": 2,
    "pump_capacity": "946 lpm x 1",
    "duration_min_range": [
      30,
      60
    ]
  },
  {
    "table": "7K",
    "level": "CL-3",
    "hazard": "Low Hazard",
    "sprinkler_density_mm_min": 6.1,
    "sprinkler_area_m2": 230,
    "hose_flow_lpm": 285,
    "hose_streams": 3,
    "pump_capacity": "1892 lpm x 1",
    "duration_min_range": [
      30,
      60
    ]
  },
  {
    "table": "7K",
    "level": "CL-4",
    "hazard": "Moderate Hazard -1",
    "sprinkler_density_mm_min": 8.1,
    "sprinkler_area_m2": 230,
    "hose_flow_lpm": 285,
    "hose_streams": 3,
    "pump_capacity": "2500 lpm x 1",
    "duration_min_range": [
      60,
      120
    ]
  },
  {
    "table": "7K",
    "level": "CL-5",
    "hazard": "Moderate Hazard -2",
    "sprinkler_density_mm_min": 12.2,
    "sprinkler_area_m2": 230,
    "hose_flow_lpm": 475,
    "hose_streams": 3,
    "pump_capacity": "3785 lpm x 1",
    "duration_min_range": [
      60,
      120
    ]
  },
  {
    "table": "7K",
    "level": "CL-6",
    "hazard": "Extra Hazard -1",
    "sprinkler_density_mm_min": 16.3,
    "sprinkler_area_m2": 230,
    "hose_flow_lpm": 475,
    "hose_streams": 3,
    "pump_capacity": "4731 lpm x 1",
    "duration_min_range": [
      60,
      120
    ]
  },
  {
    "table": "7K",
    "level": "CL-7",
    "hazard": "Extra Hazard -2",
    "sprinkler_density_mm_min": 18.3,
    "sprinkler_area_m2": 280,
    "hose_flow_lpm": 670,
    "hose_streams": 4,
    "pump_capacity": "7570 lpm x 1",
    "duration_min_range": [
      60,
      120
    ]
  },
  {
    "table": "7K",
    "level": "CL-8",
    "hazard": "High Hazard",
    "sprinkler_density_mm_min": 24.5,
    "sprinkler_area_m2": 280,
    "hose_flow_lpm": 1050,
    "hose_streams": 4,
    "pump_capacity": "4731 lpm x 2",
    "duration_min_range": [
      60,
      120
    ]
  },
  {
    "table": "7M",
    "level": "HL-1",
    "hazard": "Extra Light -1",
    "sprinkler_density_mm_min": null,
    "sprinkler_area_m2": null,
    "hose_flow_lpm": 50,
    "hose_streams": 4,
    "pump_capacity": "379 lpm x 1",
    "duration_min_range": [
      30,
      60
    ]
  },
  {
    "table": "7M",
    "level": "HL-2",
    "hazard": "Extra Light -2",
    "sprinkler_density_mm_min": null,
    "sprinkler_area_m2": null,
    "hose_flow_lpm": 170,
    "hose_streams": 4,
    "pump_capacity": "946 lpm x 1",
    "duration_min_range": [
      30,
      60
    ]
  },
  {
    "table": "7M",
    "level": "HL-3",
    "hazard": "Low Hazard",
    "sprinkler_density_mm_min": null,
    "sprinkler_area_m2": null,
    "hose_flow_lpm": 270,
    "hose_streams": 4,
    "pump_capacity": "1514 lpm x 1",
    "duration_min_range": [
      30,
      60
    ]
  },
  {
    "table": "7M",
    "level": "HL-4",
    "hazard": "Moderate -1",
    "sprinkler_density_mm_min": null,
    "sprinkler_area_m2": null,
    "hose_flow_lpm": 475,
    "hose_streams": 4,
    "pump_capacity": "2839 lpm x 1",
    "duration_min_range": [
      60,
      120
    ]
  },
  {
    "table": "7M",
    "level": "HL-5",
    "hazard": "Moderate -2",
    "sprinkler_density_mm_min": null,
    "sprinkler_area_m2": null,
    "hose_flow_lpm": 670,
    "hose_streams": 5,
    "pump_capacity": "4731 lpm x 1",
    "duration_min_range": [
      60,
      120
    ]
  },
  {
    "table": "7M",
    "level": "HL-6",
    "hazard": "Extra Hazard",
    "sprinkler_density_mm_min": null,
    "sprinkler_area_m2": null,
    "hose_flow_lpm": 670,
    "hose_streams": 6,
    "pump_capacity": "5677 lpm x 1",
    "duration_min_range": [
      60,
      120
    ]
  }
]
```

## 67. `NBC_F_6_4_1_2_MIXED_MALL_HEIGHT_CAP` — Mixed-use Assembly / Mercantile (mall) occupancy height limit (<= 30.0 m)
- **Clause:** `6.4.1.2` (SP 7 page `2844`)
- **Parameter:** `building_height_m` (`m`, `data_source=model`)
- **Comparison:** `<=` `30.0`
- **Applies When:** `{"occupancies": ["Assembly", "Mercantile"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`6.4.1.2` (p. 2844):** Buildings provided with multiple services/facilities like shopping, cinema theatres, multiplexes, restaurants/food court as part of mixed use assembly/mercantile occupancy should preferably limit the height of the assembly/ mercantile occupancy portion of the buildings to 30 m. Above this height the buildings may be used for business or residential occupancies with 240 min separation. Independent exits should be provided for such occupancy above 30 m and should not interface with exits of assembly/mercantile occupancy.
  - **`6.4.1.2` (p. 1206):** In this system, the beams shall be seated on corbels that transfer gravity loads to the adjacent columns. The beams shall be either built prismatic or with dapped ends, depending on the position of the corbel (see Fig. 10) and then post-tensioned.

## 68. `NBC_F_3_5_4_2_FIRE_WALL_DOOR_AREA` — Fire-resistant wall doorway maximum opening area (<= 5.6 sqm)
- **Clause:** `3.5.4.2` (SP 7 page `2755`)
- **Parameter:** `fire_wall_door_max_area_sqm` (`sqm`, `data_source=input`)
- **Comparison:** `<=` `5.6`
- **Applies When:** `{"table_6_applies": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`3.5.4.2` (p. 2755):** For Types 1 to 3 constructions, a doorway or opening in a fire resistant wall on any floor should be limited to 5.6 m2 in area with a maximum height/width of 2.75 m. Every wall opening should be protected with fire- resisting doors, having the fire rating of not less than 120 min. The openings in the floors should be protected by vertical enclosures extending above and below such openings, such enclosures having a fire resistance of not less than 120 min and all openings therein being protected with a fire-resisting assembly as specified in 3.5.4.6. For escalator-like openings, the smoke spill should be avoided by provision of smoke barrier (of 450 mm to 600 mm) thereby creating smoke compartment. Further, the protection should be ensured through installation of sprinklers on all sides of the cut out opening on each floor (see Fig. 5 for details). [Figure: see page image]

## 69. `NBC_F_3_5_5_3_1_SUBSTATION_SEPARATION` — Oil-filled substation / utility building distance from adjoining building (>= 6.0 m)
- **Clause:** `3.5.5.3.1` (SP 7 page `2758`)
- **Parameter:** `substation_separation_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `6.0`
- **Applies When:** `{"has_substation": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`3.5.5.3.1` (p. 2758):** A substation or a switch-station with oil filled equipment should be limited to be installed in utility building or in outdoor location. Such substation/utility building should be at least 6 m away (or as per local requirements/actual width of fire driveway) from the adjoining building(s). Substation equipment (exceeding aggregate oil capacity of 2 000 litre) in utility building should have fire rated baffle walls of 240 min rating constructed between such equipment, raised to at least 600 mm above the height of the equipment (including height of oil conservators/explosion vents) and exceeding 300 mm on each side of the equipment. All transformers where capacity exceeds 10 MVA should be protected by high velocity water spray systems/ high pressure water mist system. In addition, nitrogen injection systems may also be provided where applicable.

## 70. `NBC_F_3_5_6_4_EXIT_SIGN_MAX_SPACING` — Maximum distance from any exit access point to visible exit directional sign (<= 30 m)
- **Clause:** `3.5.6.4` (SP 7 page `2762`)
- **Parameter:** `exit_sign_max_spacing_m` (`m`, `data_source=input`)
- **Comparison:** `<=` `30.0`
- **Applies When:** `{}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`3.5.6.4` (p. 2762):** Where exit access is provided through corridors/paths, the occupants should be able to easily identify the way to exits. Exit signs should be provided such that no point in an exit access is more than 30 m from a visible exit directional sign. An exit sign indicating the direction to an exit should be provided at all changes in direction. Exits should be clearly visible and the route to reach the exits should be clearly marked and signs posted to guide the occupants of the floor concerned. Signs should be illuminated and wired to an independent electrical circuit on an alternative source of supply. The sizes and colours of the exit signs should be in accordance with good practice [F(7)]. The colour of the exit signs should be green. NOTE — This provision should not apply to A-II and A-IV occupancies less than 15 m in height. The exit sign with arrow indicating the way to the escape route should be provided at a suitable height from the floor level on the wall and should be illuminated by electric light connected to corridor circuits. All exit way marking signs should be so installed that no mechanical damage should occur to them due to moving of furniture or other heavy equipment. Further, all landings of floor should have floor indicating boards prominently indicating the number of the floor. Photo luminescent markings should be pasted at internal hydrant boxes.

## 71. `NBC_F_4_2_15_TURNSTILE_BYPASS_DIST` — Alternative hinged exit door within 3.0 m of turnstiles / access-control gates
- **Clause:** `4.2.15` (SP 7 page `2768`)
- **Parameter:** `turnstile_bypass_door_dist_m` (`m`, `data_source=input`)
- **Comparison:** `<=` `3.0`
- **Applies When:** `{"has_turnstiles": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.15` (p. 2768):** Turnstiles or similar devices that restrict travel to one direction or that are used to restrict unauthorized entry should not be so placed as to obstruct any required means of egress. Alternative door openings of required exit width should be available within 3 m of such devices, if installed.

## 72. `NBC_F_4_2_18_EXIT_WALKWAY_SLOPE` — Exit access walking surface maximum longitudinal slope (<= 5.0% / 1 in 20)
- **Clause:** `4.2.18(b)` (SP 7 page `2768`)
- **Parameter:** `exit_walkway_slope_pct` (`%`, `data_source=input`)
- **Comparison:** `<=` `5.0`
- **Applies When:** `{}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.2.18` (p. 2768):** Walking surfaces in exit access should comply with the following requirements for smooth exit: a) Walking surfaces should be nominally level; b) The slope of walking surface in the direction of travel should not exceed 1 in 20 unless the ramp requirements are met (see 4.4.2.4.3.5); c) Slope perpendicular to the direction of travel should not exceed 1 in 48; and d) Walking surfaces should be slip-resistant along the entire path of travel.

## 73. `NBC_F_4_4_2_4_3_2_HANDRAIL_PROJECTION` — Staircase handrail projection into clear width (<= 90 mm)
- **Clause:** `4.4.2.4.3.2(f),(g)` (SP 7 page `2778`)
- **Parameter:** `handrail_projection_mm` (`mm`, `data_source=input`)
- **Comparison:** `<=` `90.0`
- **Applies When:** `{"has_stairs": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.2` (p. 2778):** The internal staircases may be constructed with an external wall, or otherwise, and should comply with the following: a) Internal stairs should be constructed of non-combustible materials throughout, and should have fire resistant rating of minimum 120 min. b) A staircase should not be arranged round a lift shaft. c) Fire exits should not be used as a portion of a supply, return or exhaust air system serving adjoining areas. Any opening(s) should not be permitted in walls or in doors, separating fire exits from adjoining areas. d) No flue chimney, electromechanical equipment, air conditioning units, gas piping or electrical panels should be allowed in the stairway. e) Notwithstanding the detailed provision for exits in accordance with 4.2 and 4.3, the following minimum width should be provided for staircases for respective building typology: 1) Residential building (One or two family dwellings) : 1.00 m NOTE — For row housing with 2 storeys, the minimum width should be 0.75 m. 2) Residential building (A-I, A-II and A-III) : 1.25 m 3) Residential hotel building (A-IV and A-V) : 1.50 m 4) Assembly building : 2.00 m NOTE — The width of stairs may be accepted to be 1.50 m in case of assembly occupancy having less than 150 persons. 5) Educational building : 1.50 m 6) Institutional building : 2.00 m Maximum width of stairs in hospitals should be 2.00 m. 7) All other buildings : 1.50 m NOTE — Where staircase width is above 2.00 m, it is recommended to provide a central handrail. f) A handrail should be provided on one side of the staircase of width less than 1 500 mm, and on both sides of the staircase of width 1 500 mm and more. The projection of handrail(s) in the staircase width should not be more than 90 mm. g) Handrails may project inside the measured width by not more than 90 mm. h) The design of staircase should also take into account the following: 1) The minimum headroom in a passage under the landing of a staircase and under the staircase should be 2.2 m. 2) Access to fire sexit staircase should be through a fire door of a minimum 120 min fire resistance rating. 3) No living space, store or other fire risk should open directly into staircases. 4) The exit (including staircases) should be continuous from refuge floors or terrace level, as applicable, to the level of exit discharge. 5) No electrical shafts/air conditioning ducts or gas pipes, etc, should pass through or open in the staircases. 6) Lifts should not open in staircase (or in mid-landings). 7) No combustible material should be used for decoration/wall panelling in the staircase. 8) Beams/columns and other building features should not reduce the head room/width of the staircase. 9) The floor indication board, indicating the location/designated number of staircase, respective floor number and direction to exit discharge should be placed inside the staircase, on the wall nearest to the fire door. It should be of size not less than 300 mm × 200 mm (see Fig. 13). 10) Individual floors should be prominently indicated on the wall outside the staircase and facing it. 11) All staircase should terminate at the level of exit discharge. The access to the basement should be by a separate staircase. 12) Scissors type staircases (of type where intermingling of persons in the landing is possible or of type where both stairs use the common air space) should not be treated as part of exit.

## 74. `NBC_F_4_4_2_4_3_4_EXT_STAIR_ANGLE` — External staircase maximum inclination angle (<= 45 deg)
- **Clause:** `4.4.2.4.3.4(f)` (SP 7 page `2779`)
- **Parameter:** `external_stair_angle_deg` (`deg`, `data_source=input`)
- **Comparison:** `<=` `45.0`
- **Applies When:** `{"has_external_stair": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.4` (p. 2779):** The external staircases are the staircases provided on the external wall/facade, and should comply with the following: a) External stairs should always be kept in sound and usable condition; b) All external stairs should be directly connected to the ground; c) Entrance to the external stairs should be separate and remote from the internal staircase; d) Where an external staircase is provided, it should be ensured that the use of it at the time of fire is not prejudiced by smoke and flame from openings (for example, windows, doors) in the external face of the building. Care should be taken to ensure that no external wall or window opening opens on to or close to an external stair. If such openings exists within 3 m from an external staircase, they should be protected with fire rated doors/window assemblies with rating of at least 60 min (see Fig. 14); e) The external stairs should be constructed of non-combustible materials, and any doorway leading to it should have minimum 120 min fire resistance; f) No external staircase, should be inclined at an angle greater than 45° from the horizontal; g) External stairs should have straight flight not less than 1 500 mm wide; h) Handrails, to be provided on both sides, should be of a height not less than 1 000 mm and not exceeding 1 200 mm. There should be provisions of balusters with maximum gap of 150 mm; and j) The use of spiral staircase should be limited to low occupant load and to a building not exceeding 9 m in height. A spiral staircase should be not less than 1 500 mm in diameter and should be designed to give adequate headroom.

## 75. `NBC_F_4_4_2_4_3_4_BALUSTER_GAP` — Staircase / ramp railing maximum clear baluster gap (<= 150 mm)
- **Clause:** `4.4.2.4.3.4(h)` (SP 7 page `2779`)
- **Parameter:** `baluster_max_gap_mm` (`mm`, `data_source=input`)
- **Comparison:** `<=` `150.0`
- **Applies When:** `{"has_stairs": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.4` (p. 2779):** The external staircases are the staircases provided on the external wall/facade, and should comply with the following: a) External stairs should always be kept in sound and usable condition; b) All external stairs should be directly connected to the ground; c) Entrance to the external stairs should be separate and remote from the internal staircase; d) Where an external staircase is provided, it should be ensured that the use of it at the time of fire is not prejudiced by smoke and flame from openings (for example, windows, doors) in the external face of the building. Care should be taken to ensure that no external wall or window opening opens on to or close to an external stair. If such openings exists within 3 m from an external staircase, they should be protected with fire rated doors/window assemblies with rating of at least 60 min (see Fig. 14); e) The external stairs should be constructed of non-combustible materials, and any doorway leading to it should have minimum 120 min fire resistance; f) No external staircase, should be inclined at an angle greater than 45° from the horizontal; g) External stairs should have straight flight not less than 1 500 mm wide; h) Handrails, to be provided on both sides, should be of a height not less than 1 000 mm and not exceeding 1 200 mm. There should be provisions of balusters with maximum gap of 150 mm; and j) The use of spiral staircase should be limited to low occupant load and to a building not exceeding 9 m in height. A spiral staircase should be not less than 1 500 mm in diameter and should be designed to give adequate headroom.

## 76. `NBC_F_4_4_2_4_3_4_SPIRAL_STAIR_DIA` — Spiral staircase minimum diameter (>= 1.50 m, max building height 9.0 m)
- **Clause:** `4.4.2.4.3.4(j)` (SP 7 page `2779`)
- **Parameter:** `spiral_stair_diameter_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `1.5`
- **Applies When:** `{"has_spiral_stair": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.4.2.4.3.4` (p. 2779):** The external staircases are the staircases provided on the external wall/facade, and should comply with the following: a) External stairs should always be kept in sound and usable condition; b) All external stairs should be directly connected to the ground; c) Entrance to the external stairs should be separate and remote from the internal staircase; d) Where an external staircase is provided, it should be ensured that the use of it at the time of fire is not prejudiced by smoke and flame from openings (for example, windows, doors) in the external face of the building. Care should be taken to ensure that no external wall or window opening opens on to or close to an external stair. If such openings exists within 3 m from an external staircase, they should be protected with fire rated doors/window assemblies with rating of at least 60 min (see Fig. 14); e) The external stairs should be constructed of non-combustible materials, and any doorway leading to it should have minimum 120 min fire resistance; f) No external staircase, should be inclined at an angle greater than 45° from the horizontal; g) External stairs should have straight flight not less than 1 500 mm wide; h) Handrails, to be provided on both sides, should be of a height not less than 1 000 mm and not exceeding 1 200 mm. There should be provisions of balusters with maximum gap of 150 mm; and j) The use of spiral staircase should be limited to low occupant load and to a building not exceeding 9 m in height. A spiral staircase should be not less than 1 500 mm in diameter and should be designed to give adequate headroom.

## 77. `NBC_F_4_5_3_2_UTILITY_ROOM_FIRE_RATING` — Critical utility rooms (Electrical, UPS, Server, Lift Machine) fire enclosure (>= 120 min)
- **Clause:** `4.5.3.2` (SP 7 page `2786`)
- **Parameter:** `utility_room_fire_rating_min` (`min`, `data_source=input`)
- **Comparison:** `>=` `120.0`
- **Applies When:** `{"has_utility_room": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.5.3.2` (p. 2786):** In addition to the above floor area compartmentation, all critical utility rooms within each compartment area construction should be 2 h fire rated. Rooms such as electrical room, server room, uninterrupted power supply (UPS) room, battery room, lift machine rooms, IT networking room, main distribution frame (MDF), intermediate distribution frame (HUB/IDF rooms), main communication room (MCR room), network switch rooms, multiplexer (MUX) rooms, telecom equipment room, janitor storage room, chemical storage room, QA and QC laboratories, etc, should be enclosed from all sides and construction should be 2 h fire rated irrespective of the size/area.
  - **`4.5.3.2` (p. 2618):** A soil pipe, conveying to a drain, any solid or liquid filth, shall be circular and shall have a minimum diameter of 100 mm.

## 78. `NBC_F_4_5_3_6_COMMERCIAL_KITCHEN_FIRE_RATING` — Commercial / live-cooking kitchen fire separation rating (>= 120 min)
- **Clause:** `4.5.3.6` (SP 7 page `2786`)
- **Parameter:** `kitchen_fire_separation_min` (`min`, `data_source=input`)
- **Comparison:** `>=` `120.0`
- **Applies When:** `{"has_commercial_kitchen": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.5.3.6` (p. 2786):** All live cooking areas with any type of fuel (induction, LPG, PNG, etc) in hotels, IT parks, business buildings cafeteria, hostels, educational facility, food courts, malls, any commercial kitchens should be 120 min fire rated segregated from other areas.

## 79. `NBC_F_4_6_2_BASEMENT_INTAKE_EXHAUST_SEP` — Basement fresh supply air intake separation from smoke exhaust discharge (>= 5.0 m)
- **Clause:** `4.6.2(g)` (SP 7 page `2787`)
- **Parameter:** `basement_intake_exhaust_sep_m` (`m`, `data_source=input`)
- **Comparison:** `>=` `5.0`
- **Applies When:** `{"min_basements": 1}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`4.6.2` (p. 2787):** a) Each basement should be separately ventilated; b) Vents with cross-sectional area (aggregate) not less than 2.5 percent of the floor area spread evenly round the perimeter of the basement should be provided in the form of grilles, or breakable stall board lights or pavement lights or by way of shafts. Alternatively, a system of mechanical ventilation system may be provided. Mechanical ventilation system should be designed to permit 12 air changes per hour (ACPH) in case of fire or distress call. However, for normal operation, air changes schedule should be as given in Part D 'Building Services, Section 3 Air conditioning, Heating and Mechanical Ventilation' of this NBCS. In case of single basement, fresh-air may be considered from ramp and perimeter opening to achieve 12 ACPH ventilation requirement. c) In multi-level basements, independent air intake and smoke exhaust shafts (masonry or reinforced concrete) for respective basement levels and compartments therein should be planned with its make-up air and exhaust air fans located on the respective level and in the respective compartment. Alternatively, in multi-level basements, common intake masonry (or reinforced cement concrete) shaft may serve respective compartments aligned at all basement levels. Similarly, common smoke exhaust/outlet masonry (or reinforced cement concrete) shafts may also be planned to serve such compartments at all basement levels. All supply air and exhaust air fans on respective levels should be installed in fire resisting room of 120 min. Exhaust fans at the respective levels should be provided with back draft damper connection to the common smoke exhaust shaft ensuring complete isolation and compartmentation of floor isolation to eliminate spread of fire and smoke to the other compartments/floors. d) Due consideration should be taken for ensuring proper drainage of such shafts to avoid insanitation condition. Inlets and extracts may be terminated at ground level with stall board or pavement lights as before. Stall board and pavement lights should be in positions easily accessible to the fire brigade and clearly marked 'AIR INLET' or 'SMOKE OUTLET' with an indication of area served at or near the opening. e) Smoke from any fire in the basement should not obstruct any fire exit serving the ground and upper floors of the building. f) The smoke exhaust fans in the mechanical ventilation system should be fire rated, that is, 250 °C for 120 min. g) The smoke ventilation of the basement car parking areas should be through provision of supply and exhaust air ducts duly installed with its supports and connected to supply air and exhaust fans. Alternatively, a system of impulse fans (jet fans) may be used for meeting the requirement of smoke ventilation complying with the following: 1) Structural aspects of beams and other down stands/services should be taken care of in the planning and provision of the jet fans. 2) Fans should be fire rated, that is, 250 °C for 120 min. 3) Fans should be adequately supported to enable operations for the duration as above. 4) Power supply panels for the fans should be located in fire safe zone to ensure continuity of power supply. 5) Power supply cabling should meet circuit integrity requirement in accordance with accepted standard [F(13)]. The smoke extraction system should operate on actuation of flow switch actuation of sprinkler system. In addition, a local and/or remote 'manual start-stop control/switch' should be provided for operations by the fire fighters. Visual indication of the operation status of the fans should also be provided with the remote control. No system relating to smoke ventilation should be allowed to interface or cross the transformer area, electrical switchboard, electrical rooms or exits. Smoke exhaust system having make-up air and exhaust air system for areas other than car parking should be required for common areas and exit access corridor in basements/underground structures and should be completely separate and independent of car parking areas and other mechanical areas. Supply air should not be less than 5 m from any exhaust discharge openings. For specific details on smoke management using mechanical means, see Part D ‘Building Services, Section 3 Air Conditioning, Heating and Mechanical Ventilation’ of this NBCS.
  - **`4.6.2` (p. 2652):** Laying of pipes shall be done in accordance with good practice [E-2(20)].

## 80. `NBC_F_5_1_3_FALSE_CEILING_VOID_SPRINKLER` — Automatic sprinklers in false ceiling voids > 800 mm height
- **Clause:** `5.1.3(c)` (SP 7 page `2828`)
- **Parameter:** `false_ceiling_sprinklered` (`bool`, `data_source=input`)
- **Comparison:** `==` `1`
- **Applies When:** `{"has_false_ceiling_over_800mm": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`5.1.3` (p. 2828):** The requirements should be as given below: a) Automatic sprinklers should be installed wherever required in terms of Table 7A to Table 7J throughout the building, for uses as specified in, and in accordance with good practice [F(20)]. b) If selective sprinklering is adopted, there is a real danger of a fire starting in one of the unsprinklered area gathering momentum spreading to other areas and reaching the sprinklered areas as a fully developed fire. In such an event, the sprinklers can be rendered useless or ineffective. c) Automatic sprinklers should be installed in false ceiling voids exceeding 800 mm in height. d) Installation of sprinklers may be excluded in any area to be used for substation and DG set. e) In areas having height 17 m or above such as in atria, sprinkler installations may be rendered ineffective and hence may be avoided. f) Pressure in sprinkler system should not exceed 12 bar or else high pressure sprinkler to be installed for above 12 bar operations. g) The maximum floor area on any one floor to be protected by sprinklers supplied by any one sprinkler system riser from an installation control valve should be based on system protection area limitations considering maximum floor area on any one floor to be 4 500 m2 for all occupancies except industrial and hazardous occupancies, where Authorities should be consulted for advice based on type and nature of risk. h) Sprinkler installation control valves, should be installed inside the fire pump room. For industrial buildings, such installation control valves may be installed outside the building and Authorities should be consulted in situations where it is not possible to locate them inside the buildings. It is advisable to provide electrically operated siren for each valve outside the buildings in addition to water gongs in such case. j) The sprinkler flow switches provided should be monitored by fire alarm panel. k) It is essential to make provisions for avoiding water from sprinkler/hydrant operation entering lifts and electrical rooms. m) Ramps at all levels should be protected with sprinklers. n) The water based sprinkler systems are not suited for specific buildings for example, areas manufacturing electronic equipment, in which case alternate type of protection should only be provided. p) q) Colour of the sprinkler piping may be matched to suit the interiors; however, in such case, the piping should be provided with red colour band of about 100 mm wide, every 3 m along the length of the pipe. In no case, the sprinkler heads should be painted. r) Based on interior design or interior requirements where it is necessary to provide pendent sprinkler with no false ceiling, to achieve the sprinkler response/activation, it is required to provide about 250 mm diameter circular plate around the sprinkler.
  - **`5.1.3` (p. 1685):** In modern building technology, following high demands are made of the power distribution system and its individual components: a) long life and good service quality; b) safe protection in the event of fire; c) low fire load; d) flexibility in load location and connection, but critical in design; e) low space requirement; and f) minimum effort involved in carrying out retrofits.

## 81. `NBC_F_6_2_2_EDU_ROOM_2_DOORS` — Educational rooms with capacity > 45 persons must have >= 2 doorways
- **Clause:** `6.2.2(a)` (SP 7 page `2841`)
- **Parameter:** `large_classroom_min_doors` (`count`, `data_source=input`)
- **Comparison:** `>=` `2`
- **Applies When:** `{"occupancies": ["Educational"]}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`6.2.2` (p. 2841):** a) Every room with a capacity of over 45 persons in area should have at least two doorways. Exit doors should be operated by panic bars except that doors leading from classrooms directly to the outside may be equipped with the same type of lock as is used on classroom doors leading to corridor, with no provision whatsoever for locking against egress from the classroom. b) A building, which will have only the first floor and is accessible to not more than 20 pupils at any time, may be used for school purposes with the following exceptions: 1) Exterior walls or parts of walls which are less than 900 mm from adjacent property lines should have no openings therein. 2) Classrooms may have only one exit not less than 900 mm wide. c) Rooms or areas for use by the preschool, kindergarten, Class/Grade 1 students should be located on ground floor/level of exit discharge. Rooms or areas occupied by Class/Grade II students should be located not above one floor higher than ground floor/level of exit discharge. d) Of the minimum exits as specified in 4.4.2.4.3.1, the naturally ventilated exit staircases, may not require provision of fire door. However, fire door should be provided for all other staircases and pressurized staircases.
  - **`6.2.2` (p. 2447):** Parking areas within the building line, in basements or on lower ground or podium levels inside the building.

## 82. `NBC_F_D2_HIGHRISE_FIREFIGHTING_SHAFTS` — Minimum firefighting shafts for high-rise buildings (>= 1; >= 2 if >= 3 compartments)
- **Clause:** `D-2` (SP 7 page `2872`)
- **Parameter:** `firefighting_shaft_count` (`count`, `data_source=input`)
- **Comparison:** `>=` `1`
- **Applies When:** `{"min_height_gt_m": 15.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`D-2` (p. 2872):** One firefighting shaft should be planned for each residential building/tower, in an educational building/block, and for each compartment of institutional, assembly, business and mercantile occupancy types. In buildings/floors having three or more compartments, there should be at least two firefighting shafts to serve the compartments. For other occupancy types, requirement of firefighting shaft should be ascertained in consultation with the local fire authority. The firefighting shaft should necessarily have connectivity directly to exit discharge or through exit passageway (having 120 min fire resistance walls) to exit discharge. Staircase and fire lift lobby of a firefighting shaft should be smoke controlled as per 4.4.2.5 and Table 5. It is recommended that the pressurization requirement for staircase in firefighting shaft and for other fire exit staircases in buildings greater than 60 m in height be evaluated to limit the force required to operate the door assembly (in the direction of door opening) to not more than 133 N to set the door leaf in motion. The aspect of pressurization, door area/width and door closure should be planned in consideration to the above.

## 83. `NBC_F_D8_HELIPAD_OVER_200M` — Rooftop helipad provision for super-tall buildings (> 200 m)
- **Clause:** `D-8` (SP 7 page `2880`)
- **Parameter:** `helipad_present` (`bool`, `data_source=input`)
- **Comparison:** `==` `1`
- **Applies When:** `{"min_height_gt_m": 200.0}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`D-8` (p. 2880):** For high rise buildings above 200 m in height, provision for helipad is recommended for specific requirements like landing of fire equipment, and support facilities or other emergencies. Suitable fire protection is required for the helipad areas to enable their safe usage at all times. The firefighting facilities for rooftop helipad includes fire detection, fixed or portable firefighting foam system (oscillating foam monitor, deck integrated foam nozzles or portable foam units), fire hydrants and trained response team. Low expansion aqueous film forming foam (AFFF) can be applied to the helideck from either fixed nozzles or an oscillating nozzle, particularly on the landing pad, at the rate of 10 lpm per square foot for a duration of 10 min. Without the requirement for any additional water, buildings having helipad should use the water available for wet riser, sprinkler system, etc for foam based fire protection. This can be achieved by a suitable tee connection in the standpipe by attaching a 100 mm or 150 mm deluge valve (to control the flow of water) and extending a 100 mm or 150 mm water line from that valve, to the foam producing equipment located near (outside) the helipad area. - Special provisions

## 84. `NBC_F_E1_ATRIUM_SMOKE_EXHAUST_ACPH` — Atrium smoke extraction rate (>= 6 ACPH Business; >= 8 ACPH Hotel/Assembly)
- **Clause:** `E-1(e)` (SP 7 page `2881`)
- **Parameter:** `atrium_smoke_exhaust_acph` (`ACPH`, `data_source=input`)
- **Comparison:** `>=` `(from table_lookup)`
- **Applies When:** `{"has_atrium": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`E-1` (p. 2881):** a) In order for an atrium to be permitted in buildings, the following should be complied with: 1) Atrium should be permitted in buildings of Type 1 and Type 2 construction only. 2) The use of combustible furnishings and decorations on the floor of the atrium should be limited and sparsely distributed. b) Smoke detectors (preferably beam type or aspirating type) should be provided on the underside of each floor protruding into the atrium, at the atrium roof and adjacent to each return air intake from the atrium. Within atrium space, beam type or aspirating type smoke detectors should be used to ensure detection of smoke, considering factors such as stratification of smoke. c) Where the ceiling of the atrium is more than 17 m above the floor, water based protection (automatic sprinklers) at the ceiling of atrium is not required. In such case, travel distance allowance should be as applicable for sprinkler spaces. d) Hydrants should be available at the floor of the atrium and also at the adjoining upper spaces/floors of the atrium. Sprinklers are required to be installed for coverage of glass areas of retail, tenant and other areas adjoining the exit access corridor and atrium. Sprinklers should be at a distance of 450 mm to 600 mm enabling cooling of such glass and limiting the extent of fire and smoke to the atrium (see Fig. 22). This provision does not allow similar sprinkler installation arrangement to offset fire compartmentation requirements, in which case fire barrier is required as per relevant provisions of this Part. e) Atrium in business occupancy should be planned with 6 air changes per hour (ACPH) while atrium in hotels and assembly occupancy should be planned with 8 ACPH smoke extraction system. f) Such air changes should be planned in atrium for a height of 15 m from the top. g) Smoke exhaust fans should be capable of operating effectively at 250 °C for 120 min. h) Makeup air supply points should be located beneath the smoke layer and on the lower levels connected by the atrium. j) Makeup air should be provided by fans, openings to outside to allow infiltration, or the combination thereof. k) It is recommended that makeup air be designed at 85 percent to 95 percent of the exhaust flow rate, not including the leakage through these small paths. m) The makeup air should not cause door-opening force to exceed allowable limits. n) The makeup air velocity should not exceed 1.02 m/s is where the makeup air could come into contact with the plume unless a higher makeup air velocity is supported by engineering analysis; p) Atrium smoke management system fans should be provided with emergency power. q) If so, required by the Authority, an engineering analysis should be performed which demonstrates that the smoke system for the atrium is designed to keep the smoke layer interface 1 800 mm above the highest occupied floor level of exit access, open to the atrium, for a period equal to 1.5 times the calculated egress time or 20 min, whichever is greater.
- **Lookup Mode (inline in `evaluator.rs`):** `{"mode": "atrium_acph"}`

## 85. `NBC_F_G5_BASEMENT_PARKING_STAIR_DIST` — Automated/basement parking max distance to nearest escape stair (<= 45 m) & stair width >= 1.25 m
- **Clause:** `G-5(f)` (SP 7 page `2887`)
- **Parameter:** `parking_max_stair_dist_m` (`m`, `data_source=input`)
- **Comparison:** `<=` `45.0`
- **Applies When:** `{"min_basements": 1}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`G-5` (p. 2886):** MEANS a) Automated car parking structure can be of open parking type or enclosed types. b) Automated car parking facilities pose more hazard compared to manual parking due to following reasons: 1) High density of cars due to close stacking one over another. 2) Lack of provision on fire separation/compartmentation horizontal or vertical leading to rapid fire spread. 3) Non-availability of any person to notice/control the fire in initial stages. 4) Limited access to firefighting personnel. 5) Extensive height and depth involved with highly combustible load. c) All basements should deploy sprinkler system with not less than K 115 quick response sprinklers, with a minimum of 2 sprinkler for each vehicle with not more than 7.2 m2 coverage per sprinkler. The area of operation for basement sprinkler should not be less than 230 m2. This should be applicable to both internal combustion engines (ICE) and electric battery operated or hybrid vehicles. All the sprinklers installed should be protected with a sprinkler guard. d) All basements that deploy stack parking with one car above the other, where 2 sprinklers cannot be installed for the car below, a quick response extended coverage horizontal side wall of K 115 should be deployed. The pressure rating for this sprinkler should be based on original equipment manufacturers (OEM) recommendation based on the length and width covered. This sprinkler coverage should be within the OEM listing and approvals. Electric or hybrid car should not be parked on stack parking at any level. All the sprinklers installed should be protected with a sprinkler guard. e) All buildings with automated puzzle parking without human interface should deploy sprinklers as applicable for normal parking. However, the riser should be limited to 24 m height, and additional risers with isolation valves should be added for each riser of 15 m thereon. This is to facilitate maintenance and isolation in case of false activation of sprinklers. All the sprinklers installed should be protected with a sprinkler guard. f) Fire escape staircases, at least 1 250 mm wide should be provided at appropriate locations so that no place is more than 45 m from the nearest staircase. Horizontal walkways, at least 1 000 mm wide for access to all the areas should be provided at every parking level. g) Travel distance and means of egress should be governed by the respective sections of this NBCS. h) The hazardous areas like DG sets, transformers, HT/LT panels for the parking lot should be suitably segregated from other areas as per requirements given in this NBCS and all such areas should be protected by suitable automatic fire suppressions systems.

## 86. `NBC_F_G6_EV_PARKING_COMPARTMENT_AREA` — Basement EV parking & charging compartment maximum area (<= 1000 sqm)
- **Clause:** `G-6` (SP 7 page `2887`)
- **Parameter:** `ev_basement_compartment_sqm` (`sqm`, `data_source=input`)
- **Comparison:** `<=` `1000.0`
- **Applies When:** `{"min_basements": 1, "has_ev_parking": true}`
- **Verbatim Clause Text (`data/nbc_checker.db`):**
  - **`G-6` (p. 2887):** See also 10.7 of Part D ‘Building Services, Section 2 Electrical and Allied Installation’ of this NBCS, including regarding electrical safety and location. EV car parking are best planned in outdoors in well ventilated condition or in separate parking building at/above ground level having naturally cross-ventilated sides. Wherever EVs are designated in the regular car parking they should be segregated from other vehicles using both passive means and active measures of fire protection. The preferred locations are in the ground level and in no case below the first basement. Charging points for EVs may not be permitted below the ground level; and when permitted the same should be restricted to first basement. To enable immediate attention, the EV charging points for the EVs should be available at the entrance/first opportunity of the basement. Isolation cut-off switches (and fireman’s emergency switch) should preferably be of the automated type or when manually operated should be located at the ground level also. Active protection measure includes one or more of: water mist sprinkler system, and smart detection/monitoring system that enables early detection of thermal runaway issues that can flare up the fire should it happen. Fire suppressing materials using vermiculite/clay/mica based encapsulating agents that provide satisfactory performance may also be used. The passive protection measures include fire rated walls (preferred over fire curtains/smoke curtains), fire doors, etc and additional protection measures to protect the structural elements from possible rising heat due to fire/hot gases. In the case of basements, maximum sizes of such a compartment for the EV parking (and charging) stations should be 1 000 m2. NOTE — The above provisions may be modified based on the availability of more suitable/better extinguishing media that proves effective against such fires.

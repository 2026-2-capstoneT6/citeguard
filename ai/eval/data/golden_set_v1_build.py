"""
골든셋 v1. 교차로 범위 판례 50건(11/25 30건 + 12/9 20건)의 사실관계를 직접 읽고, 사고 당사자가 위저드에 넣을 값과
일반인 말투의 설명을 썼다. 측정 대상 모델(Gemini)과 다른 모델이 정답을 만들어 '자기 답을 자기가 채점'하는 문제를 줄인다.

- 판결 결론, 과실 비율, 법률 용어는 쓰지 않았다. 사실관계에 없는 내용은 넣지 않았다(모르면 unknown/none).
- gold_case_ids 에 정답 판례를 넣는다. 같은 사고를 다룬 1심·항소심·상고심이 DB 에 있으면 모두 정답이다(원심판결 표기로 확인).
- review: pending — 사람이 훑어보고 고칠 것.

    python -m ai.eval.data.golden_set_v1_build      # → ai/eval/data/golden_set_v1.jsonl (기존 Gemini 작성판은 _gemini 로 보관)
"""

import json
from pathlib import Path

D = Path(__file__).parent


def R(signal, road, acc, my, my_mv, other, other_mv, injury="none", desc="", night=False, weather="clear",
      width=None, first=None, my_v=(), other_v=()):
    return {"signal": signal, "road_type": road, "accident_type": acc, "weather": weather, "is_night": night,
            "my_vehicle": my, "my_movement": my_mv, "other_vehicle": other, "other_movement": other_mv,
            "road_width": width, "first_entry": first, "centerline": None, "injury_party": injury,
            "has_injury": injury not in ("none", None), "my_violations": list(my_v), "other_violations": list(other_v),
            "description": desc}


# (사건번호, [정답 case id...], 사건 종류, 형태, 요청)
ITEMS = [
 ("2015고정263", [746, 743], "형사", "u_turn", R("red", "intersection_signal", "side_impact", "car", "u_turn", "motorcycle", "straight", "other",
   "밤에 사거리 교차로에서 유턴 표시가 있는 곳에서 유턴을 했는데, 맞은편에서 직진해 오던 오토바이와 부딪혔어요. 유턴 구역 안에서 돌았지만 그때 신호는 빨간불이었어요. 오토바이 운전자가 조금 다쳤어요.", night=True)),
 ("2024고합568", [1306], "형사", "u_turn", R("green_arrow", "intersection_signal", "side_impact", "car", "u_turn", "motorcycle", "straight", "other",
   "교차로 근처 상시 유턴 구역에서 좌회전 신호로 바뀐 걸 보고, 맞은편에 차가 없는 걸 확인한 뒤 유턴했어요. 그런데 맞은편에서 오토바이가 직진해 와서 제 차 조수석 쪽과 부딪혔어요. 저는 오토바이가 빨간불에 들어왔다고 생각해요.", other_v=["signal_violation"])),
 ("97다39537", [463], "민사", "no_signal", R("unknown", "intersection_no_signal", "side_impact", "car", "straight", "car", "straight", "none",
   "신호등 없는 교차로에서 제가 다니던 좁은 길에서 먼저 교차로에 들어갔는데, 옆의 더 넓은 길에서 오던 차와 부딪혔어요. 제가 먼저 들어갔으니 상대가 기다렸어야 하는 것 아닌가요?", width="other_wider", first="me")),
 ("2020나85513", [1316, 1314, 1289], "민사", "no_signal", R("unknown", "intersection_no_signal", "side_impact", "motorcycle", "straight", "car", "straight", "me",
   "오토바이를 타고 큰길 3차로를 직진하던 중이었어요. 신호등 없는 교차로에서 옆 좁은 길에서 나온 택시가 앞을 가로질러 부딪혔어요. 좌회전하려고 서 있던 차 때문에 택시가 잘 안 보였어요. 크게 다쳤어요.", width="mine_wider", first="other")),
 ("98다14252, 14269", [467], "민사", "left_turn", R("green_arrow", "intersection_signal", "side_impact", "car", "left_turn", "motorcycle", "straight", "other",
   "퇴근 시간 막히는 네거리에서 맨 앞에 서 있다가 좌회전 신호가 들어와서 바로 좌회전했어요. 그런데 직진 신호가 이미 끝났는데도 앞차를 따라 직진해 온 오토바이와 부딪혔어요. 오토바이 운전자는 술을 마신 상태였다고 해요.", other_v=["drunk", "signal_violation"])),
 ("86다카1759", [4746], "민사", "signal", R("green", "intersection_signal", "side_impact", "truck", "straight", "van_bus", "straight", "both",
   "고속도로와 국도가 만나는 신호 있는 네거리에서 저희 픽업트럭이 신호를 받고 직진하던 중에, 빨간불인데도 속도를 줄이지 않고 달려온 승합차가 트럭 옆을 들이받았어요. 트럭 앞좌석에 정원보다 많은 사람이 타고 있었는데 그게 문제가 되나요?", other_v=["signal_violation"])),
 ("2009고단1947", [653, 650], "형사", "right_turn", R("red", "intersection_signal", "side_impact", "car", "right_turn", "car", "straight", "other",
   "택시를 몰고 신호 있는 네거리에서 빨간불일 때 우회전을 하다가, 오른쪽에서 신호를 받고 직진하던 승용차와 부딪혔어요. 그 차가 튕겨 나가 인도 변압기에 부딪히면서 타고 있던 사람들이 다쳤어요. 상대 운전자는 술을 많이 마시고 과속했다고 해요.", other_v=["drunk", "speeding"])),
 ("2009노2174", [685], "형사", "left_turn", R("red", "intersection_signal", "side_impact", "truck", "left_turn", "car", "straight", "other",
   "화물차를 몰고 신호등 있는 십자 교차로에서 좌회전하다가, 왼쪽에서 오던 차와 부딪혀 상대방 사람들이 다쳤어요. 제가 정지 신호를 못 보고 들어간 건 맞아요. 처벌이 어떻게 되는지 궁금해요.", my_v=["signal_violation"])),
 ("97도1835", [448], "형사", "right_turn", R("red", "intersection_signal", "side_impact", "car", "right_turn", "motorcycle", "straight", "other",
   "밤에 택시를 몰고 우회전하려는데 교차로 앞 횡단보도에 보행자 신호가 들어와 있었어요. 교차로 차량 신호는 빨간불이었지만 우회전이라 그대로 지나가다가, 오토바이를 탄 채로 횡단보도를 건너던 사람과 부딪혔어요. 그 횡단보도에는 차량 신호등이 따로 없었어요.", night=True)),
 ("2024다249729", [6125, 6127], "민사", "crosswalk", R("green", "intersection_signal", "side_impact", "car", "straight", "pedestrian", "jaywalking", "other",
   "삼거리 교차로 근처를 지나가는데, 2차로에 비스듬하게 주차된 차 뒤에서 사람이 갑자기 나와 부딪혔어요. 차량 신호는 초록불이었고 그 사람은 길을 가로질러 건너던 중이었어요. 치료비와 합의금을 제 보험에서 냈는데, 주차를 이상하게 한 차 쪽에도 책임을 물을 수 있나요?")),
 ("85노287", [1425], "형사", "crosswalk", R("green", "intersection_signal", "side_impact", "car", "straight", "pedestrian", "crossing_crosswalk", "other",
   "초록불을 받고 교차로를 지나가는데, 빨간불인 횡단보도를 뛰어서 건너던 사람을 피하지 못했어요. 신호를 지켰는데도 제가 처벌받을 수 있나요?")),
 ("96고단1422", [1170], "형사", "left_turn", R("green", "intersection_signal", "side_impact", "car", "left_turn", "car", "straight", "other",
   "새벽에 신호등 있는 교차로에서 좌회전하다가 맞은편에서 직진하던 택시와 부딪혔어요. 그곳이 좌회전 금지였다는 건 나중에 알았어요. 바로 세우기 어려워서 50m쯤 더 가서 멈췄는데 도망간 걸로 의심받고 있어요.", night=True)),
 ("2006노514", [1461, 1526], "형사", "signal", R("red", "intersection_signal", "side_impact", "van_bus", "straight", "motorcycle", "straight", "other",
   "시내버스를 운전하다가 사거리에서 신호를 놓치고 직진했는데, 오른쪽 길에서 역시 신호를 어기고 들어온 오토바이와 부딪히면서 급정거하는 바람에 버스 승객들이 다쳤어요. 신호 위반으로 범칙금은 이미 냈는데 또 처벌받을 수 있나요?", night=True, my_v=["signal_violation"], other_v=["signal_violation"])),
 ("91다42883", [1017], "민사", "no_signal", R("unknown", "intersection_no_signal", "side_impact", "car", "straight", "car", "straight", "none",
   "편도 2차로 신호등 없는 교차로에서 제가 먼저 교차로에 들어가 지나가고 있었는데, 오른쪽 길에서 속도를 줄이지 않고 오던 차가 제 차를 들이받았어요. 차가 많이 부서졌어요. 먼저 들어간 저도 잘못이 있다고 하는데 맞나요?", first="me")),
 ("98다18339", [5186], "민사", "signal", R("green", "intersection_signal", "side_impact", "car", "straight", "car", "straight", "none",
   "로터리 교차로에서 초록불이라 3차로로 들어갔는데, 교차로에서 교통정리하던 경찰이 수신호로 다른 방향 차들을 보내고 있었어요. 옆 차로 차들은 수신호를 보고 멈췄는데 저는 신호등만 보고 가다가 옆에서 오던 차와 부딪혔어요. 신호등과 수신호 중 뭘 따라야 하나요?", night=True)),
 ("2004고정1480", [1401], "형사", "left_turn", R("green_arrow", "intersection_signal", "side_impact", "car", "left_turn", "car", "straight", "other",
   "교차로에서 2분 넘게 신호를 기다리다가 직진·좌회전 신호에 좌회전했는데, 맞은편에서 속도를 줄이지 않고 직진해 온 택시와 부딪혔어요. 목격자 진술이 서로 달라서 제가 신호를 어겼다고 몰리고 있어요.")),
 ("2006도3441", [5912], "형사", "left_turn", R("flashing", "intersection_signal", "side_impact", "car", "left_turn", "car", "straight", "other",
   "비 오는 밤에 가로등도 없는 교차로에서 좌회전하다가, 내리막길에서 빠르게 내려오던 차와 부딪혔어요. 제 쪽은 빨간불이 깜빡이는 점멸 신호였어요. 사고 후 놀라서 바로 서지 못하고 조금 더 갔는데 도주로 보일까 걱정돼요.", night=True, weather="rain")),
 ("96다53451", [5608], "민사", "no_signal", R("unknown", "intersection_no_signal", "side_impact", "car", "straight", "truck", "straight", "me",
   "신호 없는 교차로 앞에서 멈췄다가 좌우를 보고 천천히 들어가 거의 다 지나갈 때쯤, 오른쪽에서 빠르게 달려온 덤프트럭이 제 차 옆을 들이받았어요. 덤프트럭은 다음 교차로 신호를 보고 빨리 지나가려던 것 같아요. 제 차에 타고 있던 사람들이 다쳤어요.", first="me", other_v=["speeding"])),
 ("2004다29934", [1521], "민사", "u_turn", R("unknown", "intersection_signal", "side_impact", "truck", "u_turn", "motorcycle", "straight", "other",
   "새벽에 4차로 도로 교차로의 유턴 구역에서 화물차로 유턴하다가 마주 오던 오토바이와 부딪혀 오토바이 운전자가 숨졌어요. 유턴 표시는 있었는데 언제 유턴하라는 표지는 따로 없었어요.", night=True)),
 ("97다14187", [5150], "민사", "no_signal", R("flashing", "intersection_signal", "side_impact", "car", "starting", "car", "straight", "none",
   "밤에 노란불이 깜빡이는 사거리에서 정지선에 섰다가 출발했는데, 왼쪽의 더 넓은 길에서 과속으로 달려온 택시와 부딪혔어요. 제가 먼저 지나갈 수 있을 줄 알았어요.", night=True, other_v=["speeding"])),
 ("2003도3529", [1509], "형사", "crosswalk", R("green", "crosswalk", "side_impact", "car", "straight", "pedestrian", "crossing_crosswalk", "other",
   "차가 막혀서 천천히 네거리를 향해 가던 중에, 교차로 바로 앞 횡단보도로 학생이 뛰어나와 제 차 오른쪽에 부딪혔어요. 그 횡단보도에는 보행자 신호등이 없고 교차로 차량 신호만 초록불이었어요.")),
 ("99다54004", [6039], "민사", "signal", R("unknown", "intersection_signal", "side_impact", "car", "straight", "motorcycle", "straight", "other",
   "오거리 교차로에서 제 쪽 신호등에 아무 불도 안 켜져 있어서 그냥 지나갔는데, 다른 방향에서 초록불을 받고 들어온 오토바이와 부딪혔어요. 나중에 보니 빨간불 전구가 나가 있었다고 해요. 신호등을 관리하는 쪽에도 책임이 있나요?")),
 ("99다31704", [1231], "민사", "left_turn", R("unknown", "intersection_no_signal", "head_on", "van_bus", "stopped", "truck", "straight", "other",
   "비 오는 날 신호등 없는 삼거리에서 좌회전하려고 기다리다가, 정지선을 조금 넘어 교차로 안에 차를 살짝 틀어 세워 두고 있었어요. 그런데 반대쪽 굽은 길에서 빠르게 오던 화물차가 제 차 앞부분과 부딪힌 뒤 미끄러져 길가에 있던 사람까지 다쳤어요.", weather="rain", other_v=["speeding"])),
 ("2005다7177", [1368], "민사", "left_turn", R("green", "intersection_signal", "side_impact", "truck", "straight", "car", "left_turn", "me",
   "화물차를 몰고 신호 있는 사거리를 초록불에 직진하는데, 맞은편에서 신호를 어기고 좌회전하던 승용차와 부딪혀 머리를 크게 다쳤어요. 제가 제한속도보다 빨리 달린 건 사실이에요.", my_v=["speeding"], other_v=["signal_violation"])),
 ("92도934", [540], "형사", "no_signal", R("unknown", "intersection_no_signal", "side_impact", "car", "straight", "motorcycle", "straight", "other",
   "신호등 없는 교차로를 시속 20km 정도로 천천히 지나가는데, 왼쪽 길에서 오던 오토바이와 부딪혔어요. 제가 다니던 길이 더 넓어서 제가 먼저 갈 수 있다고 생각했어요.", width="mine_wider")),
 ("95도3093", [777], "형사", "u_turn", R("red", "intersection_signal", "side_impact", "car", "u_turn", "motorcycle", "straight", "other",
   "삼거리 신호등 앞에서 빨간불일 때 유턴을 하다가 맞은편에서 오던 오토바이와 부딪혔어요. 그 자리에 유턴을 허용하거나 금지하는 표지는 아무것도 없었어요.")),
 ("2002다38767", [1497], "민사", "left_turn", R("unknown", "intersection_signal", "side_impact", "truck", "left_turn", "motorcycle", "straight", "other",
   "삼거리에 좌회전 신호가 따로 없어서, 같이 탄 사람이 횡단보도 보행자 버튼을 눌러 큰길 차량 신호가 빨간불로 바뀐 틈에 트럭으로 좌회전했어요. 그런데 큰길로 달려오던 오토바이와 트럭 뒷바퀴 쪽이 부딪혀 오토바이 운전자가 숨졌어요.")),
 ("2023노1673", [6105], "형사", "crosswalk", R("unknown", "intersection_no_signal", "side_impact", "car", "left_turn", "pedestrian", "on_roadway", "other",
   "초등학교 후문 앞 신호등 없는 교차로에서 술을 마신 상태로 좌회전하다가, 앞을 건너가던 아이를 치는 사고를 냈어요. 사고 직후 집 앞에 차를 세우고 바로 돌아왔어요.", my_v=["drunk"])),
 ("2015노3482", [747, 728], "형사", "right_turn", R("green", "intersection_signal", "side_impact", "car", "right_turn", "pedestrian", "crossing_crosswalk", "other",
   "사거리에서 우회전 차로로 천천히 우회전하며 횡단보도를 지나는데, 들어갈 때는 보행자 신호가 빨간불이었어요. 지나가는 도중에 초록불로 바뀌자마자 엄마와 기다리던 아이가 뛰어나와 제 차 옆에 부딪혔어요.")),
 ("97다47620", [5175], "민사", "left_turn", R("green_arrow", "intersection_signal", "side_impact", "motorcycle", "left_turn", "car", "straight", "both",
   "오토바이를 타고 사거리 정지선 맨 앞에서 기다리다가 신호가 바뀌자마자 좌회전했는데, 맞은편에서 빨간불로 바뀐 뒤에도 빠르게 달려온 택시와 부딪혔어요. 그 충격으로 제 오토바이가 밀리면서 뒤따르던 오토바이까지 다쳤어요.", night=True, other_v=["speeding", "signal_violation"])),
 # ── 12/9 추가 20건 (4차 멘토링: 평가셋 50건 수준) ──────────────────────────────────────────────
 ("2006나10338", [5296], "민사", "no_signal", R("unknown", "intersection_no_signal", "side_impact", "car", "straight", "car", "straight", "me",
   "새벽에 택시를 몰고 교차로를 시속 30km쯤으로 지나는데, 먼저 교차로에 들어와 있던 다른 택시의 오른쪽 문과 제 차 왼쪽 앞부분이 부딪혔어요. 저는 목을 다쳐 산재로 치료받았는데, 상대 쪽에도 잘못이 있는 것 아닌가요?", night=True, first="other")),
 ("82도3071", [6443], "형사", "signal", R("green", "intersection_signal", "side_impact", "car", "straight", "motorcycle", "left_turn", "other",
   "밤에 택시를 몰고 신호 대기선에서 기다리다가 진행 신호를 받고 천천히 직진해 교차로를 거의 다 지났을 때, 왼쪽 길에서 신호를 무시하고 좌회전해 들어온 오토바이와 부딪혔어요. 오토바이 운전자가 다리를 크게 다쳤는데 제가 처벌받나요?", night=True, other_v=["signal_violation"])),
 ("87나543", [1237], "민사", "no_signal", R("unknown", "intersection_no_signal", "side_impact", "car", "straight", "car", "straight", "me",
   "개인택시로 왕복 8차선 큰길의 2차로를 달리는데, 신호등 없는 네거리에서 큰길을 가로질러 건너던 승용차가 오른쪽을 살피지 않고 들어와 제 택시를 들이받았어요. 차가 부서지고 저는 머리와 목을 다쳤어요.", width="mine_wider")),
 ("97다14392", [5152], "민사", "no_signal", R("unknown", "intersection_no_signal", "side_impact", "van_bus", "straight", "van_bus", "straight", "both",
   "가족이 밤에 승합차를 몰고 신호 없는 사거리에 먼저 들어가 지나가는데, 오른쪽 길에서 과속으로 달려온 시내버스가 승합차 옆을 들이받아 가족과 승객이 숨졌어요. 승합차가 다니던 길이 더 넓은 편도 4차로였고 주변은 매우 어두웠어요. 그런데도 승합차 쪽 잘못이 있다고 해요.", night=True, width="mine_wider", first="me", other_v=["speeding"])),
 ("2006노2898", [736], "형사", "signal", R("unknown", "intersection_signal", "side_impact", "car", "straight", "car", "straight", "other",
   "이른 아침 면허 없이 지인 차를 몰고 사거리를 직진하다가 옆길에서 직진하던 차와 부딪혔어요. 누구 잘못인지 애매하다고 생각해서 동승자와 자리를 바꾸고 그대로 현장을 떠났는데, 도주로 처벌되나요?", my_v=["unlicensed"])),
 ("99다30428", [5211], "민사", "signal", R("green", "intersection_signal", "side_impact", "car", "straight", "car", "straight", "me",
   "겨울 이른 아침 사거리에 다가가는데 신호가 직진 신호로 바뀌어서 속도를 올려 들어갔어요. 그런데 옆길에서 정지 신호를 무시하고 들어온 택시와 부딪혀 제 차에 탄 사람이 다리를 크게 다쳤어요. 저도 좌우를 살피며 천천히 갔어야 한다는데 맞나요?", other_v=["signal_violation"])),
 ("2017도12194", [1042], "형사", "signal", R("flashing", "intersection_signal", "side_impact", "van_bus", "straight", "car", "straight", "both",
   "경찰 승합차로 강도 사건 현장에 출동하면서 사이렌과 경광등을 켜고 가다가, 밤에 빨간불이 깜빡이는 교차로에서 멈추지 않고 들어갔어요. 왼쪽에서 노란불 점멸에 따라 지나던 승용차와 부딪혀 양쪽 사람들이 다쳤어요. 긴급 출동 중이었는데도 신호 위반으로 처벌되나요?", night=True)),
 ("93재나166", [1146, 590], "민사", "signal", R("green", "intersection_signal", "side_impact", "motorcycle", "straight", "van_bus", "starting", "me",
   "오토바이를 타고 직진 신호에 사거리로 들어갔는데, 오른쪽 길에서 신호 대기하던 시외버스가 신호가 바뀌기 전에 미리 교차로 안으로 나오다가 저를 들이받아 머리를 크게 다쳤어요. 버스 기사가 목격자들에게 제가 신호를 어겼다고 말하게 해서 처음에는 제 잘못으로 처리됐어요.", other_v=["signal_violation"])),
 ("96도2461", [400], "형사", "left_turn", R("unknown", "intersection_signal", "head_on", "car", "left_turn", "car", "straight", "other",
   "신호등 있는 교차로에서 좌회전하다가 맞은편에서 직진하던 승용차와 앞부분끼리 부딪혔어요. 상대방은 제가 직진 신호에 좌회전했다고 하는데, 상대방 말이 처음과 달라졌고 사흘 뒤에 나타난 목격자도 믿기 어려워요.")),
 ("2011노2629", [665, 663], "형사", "signal", R("red", "intersection_signal", "side_impact", "car", "straight", "car", "straight", "other",
   "새벽에 택시를 몰고 사거리를 지나다가 신호를 어겼는데, 다른 방향에서 역시 신호를 어기고 들어온 승용차의 뒷문 쪽을 들이받았어요. 그 차가 돌면서 맞은편에 신호 대기 중이던 택시까지 부딪혔어요. 공제에 가입돼 있는데도 기소될 수 있나요?", night=True, my_v=["signal_violation"], other_v=["signal_violation"])),
 ("96노2499", [1156], "형사", "left_turn", R("unknown", "intersection_signal", "side_impact", "car", "left_turn", "car", "straight", "other",
   "밤에 택시로 좌회전 금지 구역에서 좌회전하다가 직진해 오던 승용차와 부딪혔어요. 그 차가 반대 차로로 넘어가 다른 차와 또 부딪혔고 운전자가 다음 날 숨졌어요. 저는 그 차가 너무 빨리 왔다고 생각해요.", night=True)),
 ("2010고단3073", [654, 655], "형사", "right_turn", R("red", "intersection_signal", "side_impact", "car", "right_turn", "car", "left_turn", "other",
   "밤에 택시로 사거리에서 직진 신호가 빨간불일 때 우회전하다가, 좌회전 신호를 받고 같은 길로 들어오던 승용차의 조수석 쪽을 들이받았어요. 우회전은 빨간불에도 할 수 있는 것 아닌가요? 신호 위반으로 처벌되는지 궁금해요.", night=True)),
 ("85도1992", [23], "형사", "signal", R("red", "intersection_signal", "side_impact", "car", "straight", "car", "straight", "other",
   "밤에 택시에 경기를 일으켜 숨을 잘 못 쉬는 두 살 아기를 태우고 병원으로 급히 가다가, 로터리 교차로에서 빨간불을 무시하고 들어가 옆에서 오던 승용차를 들이받았어요. 응급 환자를 태우고 있었는데도 신호 위반으로 처벌받나요?", night=True, my_v=["signal_violation"])),
 ("97다48241", [5176], "민사", "right_turn", R("green", "intersection_signal", "side_impact", "car", "straight", "car", "right_turn", "none",
   "새벽에 네거리에서 신호 대기하다가 직진 신호를 받고 3차로로 직진하는데, 우회전 도로에서 시속 100km쯤으로 들어온 차가 3차로까지 밀려 들어와 제 차 오른쪽을 들이받고 길가 가구점까지 들이받았어요. 화단의 나무 때문에 그 차가 오는 게 잘 보이지 않았어요.", night=True, other_v=["speeding"])),
 ("2001다56980", [773], "민사", "left_turn", R("red", "intersection_signal", "side_impact", "motorcycle", "straight", "truck", "left_turn", "me",
   "오토바이로 큰길을 직진하다가 빨간불인데 그대로 지나갔어요. 그때 옆 부대 입구에서 군용 트럭이 좌회전해 나오다가 저를 들이받아 다쳤어요. 부대 쪽 길에는 좌회전 표시가 따로 없고, 평소에는 헌병이 일반 차를 막아 줬는데 그날은 통제가 없었어요.", my_v=["signal_violation"])),
 ("2018도14262", [1041, 1069], "형사", "signal", R("yellow", "intersection_signal", "side_impact", "car", "straight", "truck", "straight", "other",
   "사거리로 들어가기 직전에 신호가 노란불로 바뀐 걸 봤지만 그대로 들어갔다가, 오른쪽에서 오던 견인차를 들이받았어요. 도로 정비가 덜 끝나서 정지선도 횡단보도도 없는 교차로였어요. 이것도 신호 위반인가요?")),
 ("2008나19119", [5381, 5318], "민사", "u_turn", R("green", "intersection_signal", "head_on", "car", "straight", "car", "u_turn", "none",
   "사거리 근처를 직진하는데, 맞은편에서 정비소 직원이 손님 차를 몰다가 직진 신호인데도 유턴을 해서 제 차 앞부분을 들이받았어요. 제 차가 밀려 회사 담벼락을 무너뜨렸고 담 안쪽에 세워 둔 다른 차까지 부서졌어요. 정비소 쪽에 물어내라고 할 수 있나요?", other_v=["signal_violation"])),
 ("83가합7358", [6289], "민사", "right_turn", R("green", "intersection_signal", "sideswipe", "bicycle", "right_turn", "van_bus", "right_turn", "me",
   "밤에 자전거를 타고 교차로에서 우회전하는데, 왼쪽에서 같이 우회전하던 시내버스가 저를 못 보고 뒷바퀴 쪽으로 치어서 크게 다쳤어요. 버스 회사는 제가 빨간불에 교차로를 직진했다고 주장해요.", night=True)),
 ("94다31259", [361], "민사", "signal", R("unknown", "intersection_signal", "side_impact", "van_bus", "straight", "van_bus", "straight", "me",
   "가족이 밤에 승합차를 몰고 신호등 있는 교차로를 지나다가, 노란불에 속도를 줄이지 않고 들어온 버스에 받혀 숨졌어요. 버스 회사는 가족이 빨간불에 들어왔다고 하고, 저희는 진행 신호에 들어갔다고 생각해요.", night=True)),
 ("2015가단36003", [726], "민사", "left_turn", R("green", "intersection_signal", "side_impact", "car", "straight", "truck", "left_turn", "none",
   "새벽에 택시를 몰고 삼거리를 직진하는데, 맞은편 트럭이 직진 신호인데도 좌회전을 해서 피하려고 핸들을 꺾다가 가드레일을 들이받았어요. 택시 앞부분이 크게 부서졌고 수리비가 차 값보다 더 나왔어요. 수리비를 전부 받을 수 있나요?", night=True, other_v=["signal_violation"])),
]


def main() -> None:
    old = D / "golden_set_v1.jsonl"
    if old.exists() and not (D / "golden_set_v1_gemini.jsonl").exists():
        old.rename(D / "golden_set_v1_gemini.jsonl")             # Gemini 가 만든 첫 판은 비교용으로 남긴다
    out = []
    for i, (no, ids, ct, shape, req) in enumerate(ITEMS, 1):
        out.append({"id": f"G{i:02d}", "request": req, "gold_case_id": ids[0], "gold_case_ids": ids, "gold_case_no": no,
                    "case_type": ct, "shape": shape, "source": "team", "review": "done"})
    old.write_text("\n".join(json.dumps(o, ensure_ascii=False) for o in out) + "\n")
    from collections import Counter
    print(f"→ {old} {len(out)}건", dict(Counter(o["shape"] for o in out)), dict(Counter(o["case_type"] for o in out)))


if __name__ == "__main__":
    main()

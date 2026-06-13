import streamlit as st
import csv
import os
import requests
import uuid 

st.set_page_config(page_title="택시-팟 매칭", page_icon="🚕", layout="centered")

# --- 날씨 API ---
API_KEY = "94e68248543553e34a3737b4a756b0e6"  
BASE_URL = "http://api.openweathermap.org/data/2.5/weather"

def get_weather(city_name):
    params = {"q": city_name, "appid": API_KEY, "units": "metric", "lang": "kr"}
    try:
        response = requests.get(BASE_URL, params=params)
        return response.json() if response.status_code == 200 else None
    except:
        return None

# CSV 파일 자동 생성
if not os.path.exists('data.csv'):
    with open('data.csv', 'w', encoding='utf-8', newline='') as f: pass
if not os.path.exists('matched.csv'):
    with open('matched.csv', 'w', encoding='utf-8', newline='') as f: pass

# --- 메인 헤더 ---
st.title("🚕 캠퍼스 택시-팟 매칭")

weather_data = get_weather("Anseong")
if weather_data:
    weather_desc = weather_data["weather"][0]["description"]
    if "비" in weather_desc or "눈" in weather_desc or "흐림" in weather_desc: 
        st.warning(f"☔ 현재 안성: **{weather_desc}** ➔ 대기시간 폭발 예상! 빠른 매칭을 권장합니다.")
    else:
        st.info(f"🌤️ 현재 안성: **{weather_desc}** ➔ 택시 타기 좋은 날씨입니다.")

# 데이터 로드
all_requests = []
registered_ids = [] 
registered_contacts = [] 

with open('data.csv', mode='r', encoding='utf-8') as file:
    for idx, row in enumerate(csv.reader(file)):
        if len(row) == 5:
            registered_ids.append(row[3]) 
            registered_contacts.append(row[4]) 
            all_requests.append({
                'id': idx, 'route': f"{row[0]} ➔ {row[1]}",
                'pax': int(row[2]), 'student_id': row[3],
                'contact_info': row[4], 'raw_row': row
            })

st.write("") 

tab1, tab2, tab3 = st.tabs(["🚕 대기열 등록", "📊 실시간 현황", "⚙️ 확인 및 취소"])

# ==========================================
# 탭 1: 대기열 등록 화면
# ==========================================
with tab1:
    st.subheader("📍 여정 및 정보 입력")
    
    col_info1, col_info2 = st.columns(2)
    with col_info1:
        student_id = st.text_input("학번 8자리 (숫자만)", max_chars=8)
    with col_info2:
        contact_info = st.text_input("연락처", placeholder="예: 010-1234-5678")

    st.write("") 
    
    # 💡 "자율 선택" 옵션 추가!
    direction = st.radio(
        "이동 방향 선택", 
        ["외부 ➔ 캠퍼스", "캠퍼스 ➔ 외부", "자율 선택"], 
        horizontal=True
    )
    
    outside_places = ["안성터미널", "평택역", "안성맞춤시장", "평택지제역", "한경국립대", "스타필드 안성", "평택대학교"]
    campus_places = ["기숙사", "정문", "후문", "본관", "내리"]
    
    # 💡 방향에 따른 동적 UI: 자율 선택 시 텍스트 입력창으로 변신
    col1, col2 = st.columns(2)
    with col1:
        if direction == "외부 ➔ 캠퍼스":
            departure = st.selectbox("출발지 선택", outside_places)
        elif direction == "캠퍼스 ➔ 외부":
            departure = st.selectbox("출발지 선택", campus_places)
        else:
            departure = st.text_input("출발지 직접 입력", placeholder="예: 이마트 안성점")
            
    with col2:
        if direction == "외부 ➔ 캠퍼스":
            destination = st.selectbox("도착지 선택", campus_places)
        elif direction == "캠퍼스 ➔ 외부":
            destination = st.selectbox("도착지 선택", outside_places)
        else:
            destination = st.text_input("도착지 직접 입력", placeholder="예: 평택고속버스터미널")

    passengers = st.number_input("현재 인원 수 (본인 포함)", min_value=1, max_value=3, value=1)

    st.write("") 
    if st.button("🚕 매칭 대기열 등록하기", use_container_width=True, type="primary"):
        # 💡 유효성 검사 로직 업데이트
        if not (student_id.isdigit() and len(student_id) == 8):
            st.error("⚠️ 학번은 반드시 8자리 숫자로만 입력해주세요.")
        elif not contact_info:
            st.error("⚠️ 연락처를 입력해주세요.")
        elif not departure or not destination: # 직접 입력 시 빈칸 방어
            st.error("⚠️ 출발지와 도착지를 모두 정확히 입력해주세요.")
        elif departure == destination:
            st.error("⚠️ 출발지와 도착지가 같습니다. 경로를 다시 확인해주세요.")
        elif student_id in registered_ids:
            st.error("🚨 이미 등록된 학번입니다!")
        elif contact_info in registered_contacts:
            st.error("🚨 이미 등록된 연락처입니다!")
        else:
            with open('data.csv', mode='a', encoding='utf-8', newline='') as file:
                csv.writer(file).writerow([departure, destination, passengers, student_id, contact_info])
            st.toast('대기열에 성공적으로 등록되었습니다!', icon='✅')
            st.rerun()

# ==========================================
# 탭 2: 매칭 알고리즘 및 실시간 현황 화면
# ==========================================
with tab2:
    st.subheader("📊 노선별 대기 현황")
    
    taxis = {} 
    matched_ids = []
    matched_rooms_info = []

    for req in all_requests:
        route = req['route']
        if route not in taxis: taxis[route] = [] 
        placed = False
        for taxi_room in taxis[route]:
            if sum(group['pax'] for group in taxi_room) + req['pax'] <= 4:
                taxi_room.append(req)
                placed = True
                break
        if not placed: taxis[route].append([req])

    for route, rooms in taxis.items():
        for room in rooms:
            if sum(group['pax'] for group in room) == 4:
                group_id = str(uuid.uuid4())[:8] 
                matched_rooms_info.append({'route': route, 'members': room, 'group_id': group_id})
                for group in room: matched_ids.append(group['id'])

    if len(matched_ids) > 0:
        st.balloons()
        
        with open('data.csv', mode='w', encoding='utf-8', newline='') as file:
            writer = csv.writer(file)
            for req in all_requests:
                if req['id'] not in matched_ids:
                    writer.writerow(req['raw_row'])

        with open('matched.csv', mode='a', encoding='utf-8', newline='') as file:
            writer = csv.writer(file)
            for room_info in matched_rooms_info:
                for member in room_info['members']:
                    writer.writerow([room_info['group_id'], room_info['route'], member['student_id'], member['contact_info'], member['pax']])
        
        st.success("🎉 새로운 택시 매칭이 성사되었습니다! [⚙️ 확인 및 취소] 탭에서 연락처를 조회하세요.")

    waiting_count = 0
    for route, rooms in taxis.items():
        for i, room in enumerate(rooms):
            current_sum = sum(group['pax'] for group in room)
            is_matched_room = any(group['id'] in matched_ids for group in room)
            
            if not is_matched_room:
                waiting_count += 1
                group_details = " + ".join([f"{group['pax']}명" for group in room])
                st.info(f"⏳ **{route}** [택시 {i+1}호차] : {current_sum}명 대기 ({group_details}) ➔ **{4 - current_sum}명 더 필요!**")

    if waiting_count == 0:
        st.write("현재 대기열이 비어있습니다. 첫 번째 동승자가 되어보세요!")

# ==========================================
# 탭 3: 관리 (확인 및 취소) 화면
# ==========================================
with tab3:
    st.subheader("🔐 내 매칭 결과 확인")
    check_id = st.text_input("등록했던 학번을 입력하세요", key="check")
    if st.button("연락처 조회", use_container_width=True):
        found = False
        my_group_id = None
        
        with open('matched.csv', mode='r', encoding='utf-8') as file:
            all_matches = list(csv.reader(file))
            for row in all_matches:
                if len(row) == 5 and row[2] == check_id:
                    my_group_id = row[0]
                    found = True
                    break
        
        if found:
            st.success("✅ 매칭 성사! 동승자 명단 및 연락망입니다.")
            for row in all_matches:
                if len(row) == 5 and row[0] == my_group_id:
                    st.write(f"- 🎓 {row[2]} ({row[4]}명) ➔ 📞 **{row[3]}**")
        else:
            st.warning("아직 매칭되지 않았거나 학번이 틀렸습니다.")

    st.divider()

    st.subheader("❌ 대기열 취소 (방 나가기)")
    cancel_id = st.text_input("대기열에서 나갈 학번을 입력하세요", key="cancel")
    if st.button("대기열 취소하기", use_container_width=True):
        if cancel_id in registered_ids:
            with open('data.csv', mode='w', encoding='utf-8', newline='') as file:
                writer = csv.writer(file)
                for req in all_requests:
                    if req['student_id'] != cancel_id:
                        writer.writerow(req['raw_row'])
            st.toast("✅ 대기열에서 정상적으로 취소되었습니다.", icon='🗑️')
            st.rerun() 
        else:
            st.error("대기열에 없는 학번입니다.")
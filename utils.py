import datetime

SITE_VECTOR_SCHEMA = {
    "issue_type": {
        "korean_main": "이슈 종류",
        "data_type": "text",
        "examples": ["measure", "conformity"],
        "korean_synonyms": ["점검 항목 유형", "부적합 유형", "조치 유형", "이슈 타입"]
    },
    "region_headquarters": {
        "korean_main": "지역",
        "data_type": "text",
        "examples": [
            "경기남부", "경기북부", "인천", "부산", "대구경북",
            "서울", "세종", "충북", "경남", "대전충남", "강원"
        ],
        "korean_synonyms": ["지역", "권역본부", "본부 지역", "현장 소속지역"]
    },
    "project_type": {
        "korean_main": "프로젝트 유형",
        "data_type": "text",
        "examples": ["단지", "주택", "일반", "조경"],
        "korean_synonyms": ["공사 종류", "프로젝트 타입", "현장 유형"]
    },
    "construction_months": {
        "korean_main": "공사 기간",
        "data_type": "integer",
        "examples": [12, 24, 36, 57],
        "korean_synonyms": ["공사 개월수", "시공 기간", "총 공사기간"]
    },
    "construction_scale": {
        "korean_main": "공사 규모",
        "data_type": "text",
        "examples": ["small", "medium", "large"],
        "korean_synonyms": ["현장 규모", "시공 규모", "프로젝트 규모"]
    },
    "construction_start_date": {
        "korean_main": "착공일",
        "data_type": "integer",
        "examples": [202201, 202312, 202401],
        "korean_synonyms": ["공사 시작일", "착공 날짜", "시공 시작"]
    },
    "construction_end_date": {
        "korean_main": "준공예정일",
        "data_type": "integer",
        "examples": [202510, 202602, 202810],
        "korean_synonyms": ["공사 종료일", "준공일", "시공 완료예정일"]
    },
    "construction_cost_krw": {
        "korean_main": "총 공사비(KRW)",
        "data_type": "bigint",
        "examples": [50000000000, 200000000000, 1049153000000],
        "korean_synonyms": ["공사비", "사업비", "시공비", "총 계약금액"]
    },
    "regular_workers": {
        "korean_main": "상주 근로자 수",
        "data_type": "integer",
        "examples": [5, 10, 25, 40],
        "korean_synonyms": ["근로자 수", "작업인원", "현장 상주 인원"]
    },
    "progress_rate": {
        "korean_main": "공정률(%)",
        "data_type": "float",
        "examples": [5.31, 20.5, 52.0, 80.1],
        "korean_synonyms": ["진척률", "시공 진행률", "공사 진행률"]
    },
    "responsible_engineer_risk_assessment": {
        "korean_main": "담당기술인 위험성평가 점수",
        "data_type": "integer",
        "examples": [1, 2, 3, 4, 5],  # 5점 척도
        "korean_synonyms": ["위험성평가", "담당자 위험평가", "리스크 점수", "기술인 평가점수"]
    },
    "tower_crane_installation": {
        "korean_main": "타워크레인 설치 여부",
        "data_type": "text",
        "examples": ["유", "무"],
        "korean_synonyms": ["T/C 설치", "타워크레인 유무", "크레인 설치 여부"]
    },
    "is_fatal": {
        "korean_main": "사망사고 여부",
        "data_type": "integer",
        "examples": [0, 1],
        "korean_synonyms": ["사망 여부", "중대사고 여부", "fatal flag"]
    },
    "num_deaths": {
        "korean_main": "사망자 수",
        "data_type": "integer",
        "examples": [0, 1, 2],
        "korean_synonyms": ["사망 인원", "사망자", "fatal count"]
    },
    "num_injuries": {
        "korean_main": "부상자 수",
        "data_type": "integer",
        "examples": [0, 1, 4, 7],
        "korean_synonyms": ["부상 인원", "부상자", "injury count"]
    }
}


SITE_SQL_SCHEMA = {
    "region_headquarters": {
        "korean_main": "지역본부",
        "data_type": "text",
        "examples": [
            "경기남부", "경기북부", "인천", "부산", "대구경북",
            "서울", "세종", "충북", "경남", "대전충남", "강원"
        ],
        "korean_synonyms": [
            "지역", "지역 본부", "권역", "현장 지역", "발주처 지역", "시공 지역"
        ]
    },
    "project_type": {
        "korean_main": "프로젝트 종류",
        "data_type": "text",
        "examples": ["단지", "주택", "일반", "조경"],
        "korean_synonyms": [
            "사업 유형", "공사 종류", "프로젝트 타입", "현장 구분"
        ]
    },
    "construction_scale": {
        "korean_main": "공사 규모",
        "data_type": "text",
        "examples": ["small", "medium", "large"],
        "korean_synonyms": [
            "규모", "현장 규모", "공사 크기", "프로젝트 규모"
        ]
    },
    "construction_start_date": {
        "korean_main": "공사 시작일",
        "data_type": "integer (YYYYMM)",
        "examples": [201912, 202001, 202210],
        "korean_synonyms": [
            "착공일", "공사 시작", "시공 시작일", "프로젝트 착공일"
        ]
    },

    "construction_end_date": {
        "korean_main": "공사 종료일",
        "data_type": "integer (YYYYMM)",
        "examples": [202508, 202502, 202612],
        "korean_synonyms": [
            "준공일", "완공일", "공사 완료일", "종료 예정일"
        ]
    },
    "construction_cost_krw": {
        "korean_main": "공사비(KRW)",
        "data_type": "bigint",
        "examples": [9582961000, 15820675000, 30000000000],
        "korean_synonyms": [
            "공사 금액", "총공사비", "사업비", "공사 비용", "예산", "비용(원)"
        ],
        "notes": "단위: KRW(대한민국 원)"
    },
    "latest_inspection_round": {
        "korean_main": "최신 점검 차수",
        "data_type": "integer",
        "examples": [1, 2, 3, 4, 10, 15, 20],
        "korean_synonyms": [
            "점검 차수", "라운드", "안전 점검 라운드", "점검횟수", "점검 회차"
        ],
        "notes": "최대 20회차까지 존재 가능"
    },
    "regular_workers": {
        "korean_main": "상시 근로자",
        "data_type": "integer",
        "examples": [2, 5, 10, 15, 40],
        "korean_synonyms": [
            "근로자 수", "작업자 수", "상주 인원", "현장 인력"
        ]
    },
    "tower_crane_installation": {
        "korean_main": "타워크레인 설치 여부",
        "data_type": "text",
        "examples": ["유", "무"],
        "korean_synonyms": [
            "타워크레인", "T/C 설치", "크레인 여부", "타워크레인 보유"
        ]
    },
    "responsible_engineer_risk_assessment": {
        "korean_main": "담당기술자 위험성평가 점수",
        "data_type": "integer",
        "examples": [1, 2, 3, 4, 5],
        "korean_synonyms": [
            "위험성 평가", "리스크 평가 점수", "기술자 평가 점수", "위험도 점수"
        ],
        "notes": "1~5점 척도"
    },
    "is_fatal": {
        "korean_main": "사망사고 여부",
        "data_type": "integer (0 또는 1)",
        "examples": [0, 1],
        "korean_synonyms": [
            "사망 여부", "치명 사고 여부", "중대재해 여부"
        ]
    },
    "num_deaths": {
        "korean_main": "사망자 수",
        "data_type": "integer",
        "examples": [0, 1, 2],
        "korean_synonyms": [
            "사망 인원", "사망 규모", "치명 인명피해"
        ]
    },
    "num_injuries": {
        "korean_main": "부상자 수",
        "data_type": "integer",
        "examples": [0, 1, 2, 3],
        "korean_synonyms": [
            "부상 인원", "부상자", "부상 규모", "인명피해(부상)"
        ]
    },
    "construction_months": {
        "korean_main": "공사 기간(개월)",
        "data_type": "integer",
        "examples": [36, 41, 55, 60, 69],
        "korean_synonyms": [
            "공사기간", "총 공사기간", "시공기간", "기간(개월)"
        ]
    }
}

# -------------------------------------------------------------------
# Schema Descriptions for NL2SQL
# -------------------------------------------------------------------
SCHEMA_DESCRIPTIONS = {
    "region": {
        "korean_main": "지역",
        "data_type": "text",
        "examples": [
            "기타", "경기도", "경상남도", "서울특별시", "경상북도", 
            "충청남도", "인천광역시", "충청북도", "부산광역시", "전라남도"
        ],
        "korean_synonyms": [
            "사고 지역", "발생 지역", "현장 위치", "시공 지역", "행정 구역"
        ]
    },
    "date": {
        "korean_main": "날짜",
        "data_type": "date",
        "examples": [
            "2023-09-02", "2024-01-15", "2022-11-20" 
            # (날짜는 상위 카운트보다 형식 예시가 중요하므로 대표적인 형식 유지)
        ],
        "korean_synonyms": [
            "사고일", "발생일", "사고 발생 날짜", "날짜 정보"
        ]
    },
    "time": {
        "korean_main": "시간",
        "data_type": "time without time zone",
        "examples": [
            "13:00:00", "09:30:00", "15:45:00"
            # (시간도 상위 카운트보다 형식 예시가 중요함)
        ],
        "korean_synonyms": [
            "사고 시간", "발생 시간", "시각", "사고 시각"
        ]
    },
    "season": {
        "korean_main": "계절",
        "data_type": "text",
        "examples": [
            "봄", "가을", "여름", "겨울"
        ],
        "korean_synonyms": [
            "발생 계절", "시공 계절", "작업 시기"
        ]
    },
    "day_night": {
        "korean_main": "주/야간",
        "data_type": "text",
        "examples": [
            "주간", "야간"
        ],
        "korean_synonyms": [
            "주간/야간", "시간대 구분", "주/야"
        ]
    },
    "time_slot": {
        "korean_main": "시간 구간",
        "data_type": "text",
        "examples": [
            "오전", "오후"
        ],
        "korean_synonyms": [
            "오전/오후", "작업 시간대", "일과 시간"
        ]
    },
    "weather": {
        "korean_main": "날씨",
        "data_type": "text",
        "examples": [
            "맑음", "흐림", "강우", "안개", "강설", "강풍"
        ],
        "korean_synonyms": [
            "기상 상태", "기후", "당일 날씨", "현장 기상"
        ]
    },
    "temperature": {
        "korean_main": "온도",
        "data_type": "integer",
        "examples": [24, 10, 0, 30], # (대표값 유지)
        "korean_synonyms": [
            "기온", "섭씨 온도", "현장 온도", "작업 온도"
        ]
    },
    "humidity": {
        "korean_main": "습도",
        "data_type": "integer",
        "examples": [86, 55, 90, 45], # (대표값 유지)
        "korean_synonyms": [
            "습기", "상대 습도", "현장 습도"
        ]
    },
    "fatalities_number": {
        "korean_main": "사망자 수",
        "data_type": "integer",
        "examples": [0, 1, 2],
        "korean_synonyms": [
            "사망자", "사망 인원", "사망자 규모", "인명피해 사망"
        ]
    },
    "injuries_number": {
        "korean_main": "부상자 수",
        "data_type": "integer",
        "examples": [1, 0, 2, 3],
        "korean_synonyms": [
            "부상자", "부상 인원", "부상 규모", "인명피해 부상"
        ]
    },
    "fatality_flag": {
        "korean_main": "사망사고 여부",
        "data_type": "text",
        "examples": ["비사망", "사망"],
        "korean_synonyms": [
            "사망 여부", "치명적 사고", "중대 재해 여부"
        ]
    },
    "facility_major_category": {
        "korean_main": "시설물 대분류",
        "data_type": "text",
        "examples": [
            "건축", "토목", "산업환경설비"
        ],
        "korean_synonyms": [
            "시설물 종류", "시설 대분류", "구조물 분류", "현장 시설 구분", "작업 시설 대분류", "시설 유형 대분류"
        ]
    },
    "facility_mid_category": {
        "korean_main": "시설물 중분류",
        "data_type": "text",
        "examples": [
            "건축물", "상하수도", "도로", "기타", "교량", 
            "하천", "터널", "철도", "항만", "옹벽 및 절토사면"
        ],
        "korean_synonyms": [
            "시설 중분류", "시설물 세부구분", "구조물 중분류", "현장 시설 중간분류", "시설 세부분류"
        ]
    },
    "facility_minor_category": {
        "korean_main": "시설물 소분류",
        "data_type": "text",
        "examples": [
            "공동주택", "공장", "업무시설", "교육연구시설", "근린생활시설", 
            "기타", "도로", "창고시설", "하수도", "문화 및 집회시설"
        ],
        "korean_synonyms": [
            "시설물 상세유형", "시설 소분류", "구조물 소분류", "시설 세부 항목", "시설 세분화 유형"
        ]
    },
    "construction_type": {
        "korean_main": "공사종류",
        "data_type": "text",
        "examples": [
            "건축/건축물/공동주택", "건축/건축물/공장", "건축/건축물/업무시설", 
            "건축/건축물/교육연구시설", "건축/건축물/근린생활시설", "토목/도로/도로", 
            "건축/건축물/창고시설", "토목/상하수도/하수도", "건축/건축물/기타", "건축/건축물/문화 및 집회시설"
        ],
        "korean_synonyms": [
            "공사 유형", "작업 종류", "시공 종류", "공사 타입", "시공 방식", "공사 형태"
        ]
    },
    "human_accident_type": {
        "korean_main": "인적사고종류",
        "data_type": "text",
        "examples": [
            "넘어짐", "떨어짐", "물체에 맞음", "끼임", "부딪힘", 
            "기타", "절단, 베임", "깔림", "질병", "찔림"
        ],
        "korean_synonyms": [
            "인적사고 대분류", "사람 사고 대분류", "인적 재해 대분류", "인명사고 대분류", "재해자 사고 유형"
        ]
    },
    "trade_major_category": {
        "korean_main": "공종(대분류)",
        "data_type": "text",
        "examples": [
            "건축", "토목", "기타", "기계설비", "전기설비", "산업설비", "통신설비"
        ],
        "korean_synonyms": [
            "공종 대분류", "작업 공종 대분류", "시공 공종 대분류", "건설 공종 대분류"
        ]
    },
    "trade_minor_category": {
        "korean_main": "공종(소분류)",
        "data_type": "text",
        "examples": [
            "철근콘크리트공사", "가설공사", "기타", "해체 및 철거공사", "토공사", 
            "기계설비공사", "철골공사", "건축물 부대공사", "수장공사", "미장공사"
        ],
        "korean_synonyms": [
            "공종 소분류", "세부 공종", "작업 공종 소분류", "시공 공종 소분류"
        ]
    },
    "accident_object_major": {
        "korean_main": "사고객체(대분류)",
        "data_type": "text",
        "examples": [
            "가시설", "건설자재", "기타", "건설공구", "건설기계", 
            "시설물", "부재", "토사 및 암반", "질병"
        ],
        "korean_synonyms": [
            "사고 객체 대분류", "위험요인 대분류", "사고 원인물 대분류", "사고 관련 대상(대분류)"
        ]
    },
    "accident_object_minor": {
        "korean_main": "사고객체(소분류)",
        "data_type": "text",
        "examples": [
            "기타", "자재", "공구류", "거푸집", "비계", 
            "철근", "건물", "작업발판", "기타 가시설", "흙막이가시설"
        ],
        "korean_synonyms": [
            "사고 객체 소분류", "위험요인 소분류", "사고 원인물 소분류", "사고 관련 대상(소분류)"
        ]
    },
    "work_process": {
        "korean_main": "작업프로세스",
        "data_type": "text",
        "examples": [
            "설치작업", "해체작업", "이동", "운반작업", "기타", 
            "정리작업", "조립작업", "형틀 및 목공", "마감작업", "타설작업"
        ],
        "korean_synonyms": [
            "작업 과정", "작업 절차", "작업 흐름", "작업 단계", "공정 프로세스"
        ]
    }
}

SIF_CASE_VECTOR_SCHEMA = {
    "trade": {
        "korean_main": "공종",
        "data_type": "text",
        "examples": [
            "마감공사", "공통공사", "전기, 기계설비공사", "철근콘크리트공사", "철골공사", 
            "기타 토목공사", "토공사", "조경공사", "도로 및 포장공사", "터널공사"
        ],
        "korean_synonyms": [
            "공사 종류", "작업 공종", "공종 구분", "대공종"
        ]
    },
    "task": {
        "korean_main": "작업(대분류)",
        "data_type": "text",
        "examples": [
            "판넬 등 외부마감 작업", "기계설비 작업", "거푸집 작업", "철골 작업", "전기 설비 작업", 
            "안전가시설 작업", "기타(작업환경, 청소 등)", "철거, 해체", "도장작업", "조적, 미장 및 견출작업"
        ],
        "korean_synonyms": [
            "주요 작업", "작업 분류", "상위 작업명", "작업 유형"
        ]
    },
    "unit_task": {
        "korean_main": "단위작업(세부)",
        "data_type": "text",
        "examples": [
            "판넬 등 외부마감 시공", "기계설비 설치", "철골 부재 인양, 조립", "기타(작업환경, 청소 등)", 
            "철거 및 해체", "실외 도장", "거푸집 동바리 조립", "맨홀 및 관 부설", "안전가시설(비계)", "미장 및 견출 시공"
        ],
        "korean_synonyms": [
            "세부 작업", "구체적 작업", "상세 작업명", "단위 작업", "개별 작업"
        ]
    },
    "year": {
        "korean_main": "연도",
        "data_type": "integer",
        "examples": [2017, 2021, 2022, 2023],
        "korean_synonyms": [
            "발생 연도", "사고 년도", "년도", "해"
        ]
    },
    "month": {
        "korean_main": "월",
        "data_type": "integer",
        "examples": [3, 6, 9, 12],
        "korean_synonyms": [
            "발생 월", "달", "사고 월"
        ]
    },
    "season": {
        "korean_main": "계절",
        "data_type": "text",
        "examples": [
            "spring", "summer", "autumn", "winter"
        ],
        "korean_synonyms": [
            "계절", "시기", "발생 계절"
        ]
    }
}

SIF_CASE_SQL_SCHEMA = {
    "trade": {
        "korean_main": "공종",
        "data_type": "text",
        "examples": ["철근콘크리트공사", "가설공사", "토공사", "기계설비공사", "철골공사"],
        "korean_synonyms": ["작업 공종", "시공 공종"]
    },
    "task": {
        "korean_main": "작업",
        "data_type": "text",
        "examples": ["거푸집 조립", "비계 설치", "철근 배근", "굴착", "용접"],
        "korean_synonyms": ["세부 작업", "작업 내용"]
    },
    "causal_object": {
        "korean_main": "기인물",
        "data_type": "text",
        "examples": ["비계", "거푸집", "사다리", "굴착기", "크레인"],
        "korean_synonyms": ["사고 원인물", "위험 기계 기구"]
    },
    "causal_factor": {
        "korean_main": "기인요인",
        "data_type": "text",
        "examples": ["안전난간 미설치", "작업발판 고정 불량", "개인보호구 미착용"],
        "korean_synonyms": ["사고 원인", "발생 요인"]
    },
    "year": {
        "korean_main": "연도",
        "data_type": "integer",
        "examples": [2023, 2022, 2021],
        "korean_synonyms": ["발생 연도", "사고 년도"]
    },
    "month": {
        "korean_main": "월",
        "data_type": "integer",
        "examples": [1, 5, 8, 12],
        "korean_synonyms": ["발생 월", "사고 월"]
    },
    "season": {
        "korean_main": "계절",
        "data_type": "text",
        "examples": ["봄", "여름", "가을", "겨울"],
        "korean_synonyms": ["발생 계절"]
    }
}

def trim_messages(history, max_turns=5):
    """
    Trims the chat history to keep only the system message and the last `max_turns` exchanges.
    """
    if not history:
        return []
    system_msg = [m for m in history if m["role"] == "system"]
    non_system = [m for m in history if m["role"] != "system"]
    return system_msg + non_system[-(max_turns * 2):]

def generate_schema_for_llm(table_name, inspector, schema_descriptions=None):
    """
    Generates a schema description string for the LLM.
    """
    if schema_descriptions is None:
        schema_descriptions = {}
    
    columns = inspector.get_columns(table_name)
    
    schema_info = f"테이블명: {table_name}\n\n"
    schema_info += "컬럼 목록:\n"
    
    for col in columns:
        col_name = col['name']
        col_type = str(col['type'])
        
        # Add Korean description if available
        if col_name in schema_descriptions:
            desc = schema_descriptions[col_name]
            korean_main = desc.get('korean_main', '')
            synonyms = desc.get('korean_synonyms', [])
            schema_info += f"  - {col_name} ({col_type}): {korean_main}"
            if synonyms:
                schema_info += f" [동의어: {', '.join(synonyms[:3])}]"
            schema_info += "\n"
        else:
            schema_info += f"  - {col_name} ({col_type})\n"
    
    return schema_info

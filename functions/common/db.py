import firebase_admin
from firebase_admin import credentials
from firebase_admin import firestore
import os

# 이미 초기화되었는지 확인 (Cloud Functions 환경에서 중복 초기화 방지)
if not firebase_admin._apps:
    
    # 1. 현재 파일(db.py)의 경로를 기준으로 프로젝트 루트 찾기
    # db.py -> common -> functions -> [프로젝트 루트]
    current_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(os.path.dirname(current_dir))
    
    # 2. scripts 폴더 안의 키 파일 경로 완성
    local_key_path = os.path.join(project_root, "scripts", "serviceAccountKey.json")
    
    if os.path.exists(local_key_path):
        # 로컬: 키 파일 사용
        cred = credentials.Certificate(local_key_path)
        firebase_admin.initialize_app(cred, {
            'storageBucket': 'runners-high-capstone.firebasestorage.app'
        })
        print(f"✅ 로컬 인증 모드: {local_key_path}")
    else:
        # 배포(Cloud): 자동 인증 사용
        # (서버에는 scripts 폴더를 안 올리거나, gitignore 처리했으므로 이쪽으로 빠짐)
        cred = credentials.ApplicationDefault()
        firebase_admin.initialize_app(cred, {
            'storageBucket': 'runners-high-capstone.firebasestorage.app'
        })
        print("☁️ 클라우드 인증 모드")

db = firestore.client()

# Library · 시청각자료실 (v3)

태국 드라마 4편(*The Loyal Pin*, *Whale Store xoxo*, *Pluto*, *Us*)의 핵심 태국어 회화 패턴 162개와 실제 본편 장면 790개(총 50화 · 201파트)를 Kinfolk 에디토리얼 무드로 통합한 정적 PWA 웹앱입니다.

## 폴더 구성

```text
.
├── index.html               # 통합 앱 엔진 (Kinfolk Library 서재 → 드라마 홈 → 학습 화면)
├── manifest.webmanifest     # 통합 PWA 매니페스트 (start_url: ./index.html)
├── sw.js                    # 통합 서비스 워커 (v3 · covers/data 네트워크 우선 갱신 + 4단계 폴백)
├── covers/
│   ├── loyal-pin.jpg
│   ├── whale-store.jpg
│   ├── pluto.jpg
│   └── us.jpg
├── data/
│   ├── catalog.js           # 책장 목록 (새 드라마 추가 시 여기 1블록만 추가)
│   ├── loyal-pin.js
│   ├── whale-store.js
│   ├── pluto.js
│   └── us.js
├── icons/
│   ├── icon-512.png
│   ├── icon-192.png
│   ├── apple-touch-icon.png
│   └── favicon-32.png
└── README.md
```

## 새 드라마 추가 / 커버 교체 방법

- **커버 교체**: `covers/<id>.jpg`를 같은 이름으로 덮어쓰기 업로드하면 `sw.js`의 네트워크 우선 정책 덕분에 새로고침만으로 최신 커버가 반영됩니다.
- **새 드라마 추가**: `covers/<새아이디>.jpg`와 `data/<새아이디>.js`를 올린 뒤 `data/catalog.js` 배열에 1블록만 추가하면 책장에 새 책이 자동으로 꽂힙니다.

---

Library 시청각자료실 | ㅇㅣㄹ ㅇㅕ

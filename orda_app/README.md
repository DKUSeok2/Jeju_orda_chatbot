# 📱 Orda App

제주도 여행을 위한 Flutter 기반 크로스 플랫폼 모바일 앱입니다. AI 챗봇과 대화하며 맞춤형 여행 정보를 받을 수 있습니다.

## ✨ 주요 기능

### 🤖 AI 챗봇
- 자연스러운 한국어 대화
- 제주도 여행 정보 실시간 제공
- 맞춤형 여행지 추천

### 🗺️ 여행 계획
- 일정 관리
- 장소 탐색
- 지도 기반 네비게이션

### 👤 사용자 관리
- 회원가입/로그인
- 프로필 관리
- 채팅 히스토리

### 🎨 직관적 UI/UX
- 깔끔한 디자인
- 부드러운 애니메이션
- 반응형 레이아웃

## 🏗️ 기술 스택

- **Framework**: Flutter 3.0+
- **Language**: Dart
- **State Management**: Provider / Riverpod
- **HTTP Client**: Dio
- **Local Storage**: SharedPreferences
- **Fonts**: Pretendard (한글 최적화)

## 🚀 빠른 시작

### 사전 요구사항

- Flutter SDK 3.0 이상
- Dart SDK 2.17 이상
- iOS 개발: Xcode 14+, macOS
- Android 개발: Android Studio, JDK 11+

### 1. Flutter 설치 확인

```bash
flutter --version
flutter doctor
```

### 2. 의존성 설치

```bash
cd orda_app
flutter pub get
```

### 3. 백엔드 서버 실행 확인

앱을 실행하기 전에 백엔드 서버가 실행 중인지 확인하세요:
- Backend API: http://localhost:8000
- AI Chatbot: http://localhost:8002

### 4. 앱 실행

```bash
# 사용 가능한 디바이스 확인
flutter devices

# iOS 시뮬레이터에서 실행
flutter run -d iPhone

# Android 에뮬레이터에서 실행
flutter run -d emulator-5554

# 특정 디바이스 지정 없이 실행
flutter run
```

### 5. 디버그 모드 실행

```bash
flutter run --debug
```

### 6. 릴리스 빌드

```bash
# iOS
flutter build ios --release

# Android
flutter build apk --release
flutter build appbundle --release
```

## 📁 프로젝트 구조

```
orda_app/
├── lib/                      # Dart 소스 코드
│   ├── main.dart            # 앱 엔트리포인트
│   ├── screens/             # 화면 위젯
│   │   ├── home_screen.dart
│   │   ├── chat_screen.dart
│   │   ├── map_screen.dart
│   │   └── profile_screen.dart
│   ├── widgets/             # 재사용 위젯
│   │   ├── chat_bubble.dart
│   │   ├── bottom_nav.dart
│   │   └── custom_button.dart
│   ├── utils/               # 유틸리티 함수
│   │   ├── api_service.dart
│   │   ├── auth_manager.dart
│   │   └── constants.dart
│   ├── models/              # 데이터 모델
│   │   ├── user.dart
│   │   ├── message.dart
│   │   └── place.dart
│   └── providers/           # 상태 관리
│       └── app_state.dart
│
├── assets/                  # 리소스 파일
│   ├── images/             # 이미지
│   │   ├── main/           # 메인 아이콘
│   │   └── chat/           # 채팅 관련 이미지
│   └── fonts/              # 폰트
│       ├── Pretendard-Regular.ttf
│       └── Pretendard-Bold.ttf
│
├── ios/                    # iOS 프로젝트
├── android/                # Android 프로젝트
├── macos/                  # macOS 프로젝트 (선택)
│
├── pubspec.yaml           # 프로젝트 설정 및 의존성
├── .gitignore            # Git 제외 파일
└── README.md             # 이 문서
```

## 🎨 화면 구성

### 1. 홈 화면
- 제주도 여행 정보 카드
- 인기 여행지 추천
- 빠른 액션 버튼

### 2. 채팅 화면
- AI 챗봇과 실시간 대화
- 메시지 히스토리
- 이미지 첨부 (향후 추가)

### 3. 지도 화면
- 제주도 전체 지도
- 장소 마커 표시
- 경로 안내

### 4. 프로필 화면
- 사용자 정보
- 설정
- 로그아웃

## 📡 API 연동

### API 베이스 URL 설정

`lib/utils/constants.dart`:

```dart
class ApiConstants {
  // 개발 환경
  static const String baseUrl = 'http://localhost:8000/api/v1';
  static const String chatbotUrl = 'http://localhost:8002';
  
  // 프로덕션 환경 (배포 시 변경)
  // static const String baseUrl = 'https://api.yourserver.com/api/v1';
  // static const String chatbotUrl = 'https://chatbot.yourserver.com';
}
```

### API 서비스 사용 예시

```dart
import 'package:dio/dio.dart';

class ApiService {
  final Dio _dio = Dio();
  
  Future<Map<String, dynamic>> sendMessage(String message) async {
    try {
      final response = await _dio.post(
        '${ApiConstants.chatbotUrl}/chat',
        data: {'message': message},
        options: Options(
          headers: {'Authorization': 'Bearer $token'},
        ),
      );
      return response.data;
    } catch (e) {
      throw Exception('Failed to send message: $e');
    }
  }
}
```

## 🎨 디자인 시스템

### 색상 팔레트

```dart
class AppColors {
  static const Color primary = Color(0xFF4A90E2);
  static const Color secondary = Color(0xFF50E3C2);
  static const Color background = Color(0xFFF5F5F5);
  static const Color text = Color(0xFF333333);
  static const Color textLight = Color(0xFF999999);
}
```

### 타이포그래피

```dart
class AppTextStyles {
  static const TextStyle heading = TextStyle(
    fontFamily: 'Pretendard',
    fontSize: 24,
    fontWeight: FontWeight.bold,
  );
  
  static const TextStyle body = TextStyle(
    fontFamily: 'Pretendard',
    fontSize: 16,
    fontWeight: FontWeight.normal,
  );
}
```

## 🔧 설정

### pubspec.yaml

주요 의존성:

```yaml
dependencies:
  flutter:
    sdk: flutter
  
  # HTTP 통신
  dio: ^5.0.0
  
  # 상태 관리
  provider: ^6.0.0
  
  # 로컬 저장소
  shared_preferences: ^2.0.0
  
  # UI 컴포넌트
  flutter_svg: ^2.0.0
  cached_network_image: ^3.2.0
  
  # 유틸리티
  intl: ^0.18.0

dev_dependencies:
  flutter_test:
    sdk: flutter
  flutter_lints: ^2.0.0
```

## 🧪 테스트

### 단위 테스트

```bash
flutter test
```

### 위젯 테스트

```bash
flutter test test/widget_test.dart
```

### 통합 테스트

```bash
flutter test integration_test
```

## 📱 플랫폼별 설정

### iOS 설정

`ios/Runner/Info.plist`에 권한 추가:

```xml
<key>NSLocationWhenInUseUsageDescription</key>
<string>위치 기반 여행지 추천을 위해 필요합니다</string>

<key>NSCameraUsageDescription</key>
<string>여행 사진 업로드를 위해 필요합니다</string>
```

### Android 설정

`android/app/src/main/AndroidManifest.xml`에 권한 추가:

```xml
<uses-permission android:name="android.permission.INTERNET"/>
<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION"/>
<uses-permission android:name="android.permission.CAMERA"/>
```

## 🐛 문제 해결

### Flutter Doctor 오류

```bash
flutter doctor -v
flutter doctor --android-licenses
```

### 의존성 충돌

```bash
flutter pub cache repair
flutter pub get
```

### iOS 빌드 실패

```bash
cd ios
pod install
pod update
cd ..
flutter clean
flutter pub get
```

### Android 빌드 실패

```bash
cd android
./gradlew clean
cd ..
flutter clean
flutter pub get
```

### API 연결 실패

iOS 시뮬레이터나 Android 에뮬레이터에서 localhost 접속:
- iOS: `http://localhost:8000`
- Android: `http://10.0.2.2:8000`

## 🚀 배포

### iOS App Store

1. Apple Developer 계정 필요
2. Xcode에서 서명 설정
3. Archive 생성
4. App Store Connect에 업로드

```bash
flutter build ios --release
```

### Google Play Store

1. Google Play Console 계정 필요
2. 키스토어 생성 및 서명
3. AAB 파일 생성

```bash
flutter build appbundle --release
```

## 📊 성능 최적화

### 이미지 최적화
```dart
// Cached Network Image 사용
CachedNetworkImage(
  imageUrl: imageUrl,
  placeholder: (context, url) => CircularProgressIndicator(),
  errorWidget: (context, url, error) => Icon(Icons.error),
)
```

### 리스트 최적화
```dart
// ListView.builder 사용
ListView.builder(
  itemCount: items.length,
  itemBuilder: (context, index) => ItemWidget(items[index]),
)
```

## 🔄 업데이트 로그

### v1.0.0 (2024-12-29)
- ✅ 초기 릴리스
- ✅ AI 챗봇 연동
- ✅ 사용자 인증
- ✅ 기본 UI/UX

## 📞 지원

문제가 발생하면 [GitHub Issues](https://github.com/DKUSeok2/Jeju_orda_chatbot/issues)에 등록해주세요.

---

⭐ **Star를 눌러주시면 프로젝트 발전에 큰 도움이 됩니다!**


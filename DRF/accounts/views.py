from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.utils.http import url_has_allowed_host_and_scheme

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, serializers
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from drf_spectacular.utils import extend_schema, inline_serializer
from drf_spectacular.types import OpenApiTypes

from .forms import SignUpForm


DEFAULT_REDIRECT = '/community/'


def _safe_next(request):
    """next 파라미터를 안전하게 정리. 외부 URL/잘못된 값이면 기본 경로 사용."""
    next_url = request.GET.get('next', '') or ''
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}
    ):
        return next_url
    return DEFAULT_REDIRECT


# ── HTML 렌더링 뷰 (GET 전용) ────────────────────────────────────

def signup_view(request):
    if request.user.is_authenticated:
        return redirect(_safe_next(request))
    next_url = _safe_next(request)
    return render(request, 'accounts/signup.html', {'next': next_url})


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_safe_next(request))
    next_url = _safe_next(request)
    return render(request, 'accounts/login.html', {'next': next_url})


def logout_view(request):
    logout(request)
    return redirect('accounts:login')


# ── JWT API 뷰 (JSON POST) ───────────────────────────────────────

class LoginAPIView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        request=inline_serializer("LoginRequest", {
            "username": serializers.CharField(),
            "password": serializers.CharField(),
        }),
        responses=inline_serializer("LoginResponse", {
            "access": serializers.CharField(),
            "refresh": serializers.CharField(),
            "username": serializers.CharField(),
        }),
        description="JWT 로그인 — username/password로 access·refresh 토큰 발급",
    )
    def post(self, request):
        username = request.data.get('username', '').strip()
        password = request.data.get('password', '')

        if not username or not password:
            return Response(
                {'error': '아이디와 비밀번호를 입력하세요.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response(
                {'error': '아이디 또는 비밀번호가 틀렸습니다.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        login(request, user)  # Django 세션도 함께 생성 (@login_required 호환)
        refresh = RefreshToken.for_user(user)
        return Response({
            'access':   str(refresh.access_token),
            'refresh':  str(refresh),
            'username': user.username,
        })


class SignupAPIView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        request=OpenApiTypes.OBJECT,
        responses=inline_serializer("SignupResponse", {
            "access": serializers.CharField(),
            "refresh": serializers.CharField(),
            "username": serializers.CharField(),
        }),
        description="회원가입 — SignUpForm 필드(username/password 등) 검증 후 토큰 발급",
    )
    def post(self, request):
        form = SignUpForm(request.data)
        if not form.is_valid():
            return Response(
                {'errors': form.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = form.save()
        login(request, user)
        refresh = RefreshToken.for_user(user)
        return Response({
            'access':   str(refresh.access_token),
            'refresh':  str(refresh),
            'username': user.username,
        }, status=status.HTTP_201_CREATED)


class LogoutAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        request=inline_serializer("LogoutRequest", {
            "refresh": serializers.CharField(required=False),
        }),
        responses=inline_serializer("LogoutResponse", {
            "message": serializers.CharField(),
        }),
        description="로그아웃 — refresh 토큰 전달 시 블랙리스트 처리",
    )
    def post(self, request):
        # refresh 토큰이 전달되면 만료 처리
        refresh_token = request.data.get('refresh')
        if refresh_token:
            try:
                RefreshToken(refresh_token).blacklist()
            except Exception:
                pass
        logout(request)
        return Response({'message': '로그아웃 되었습니다.'})

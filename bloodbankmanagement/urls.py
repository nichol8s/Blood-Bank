from django.contrib.auth import views as auth
from django.urls import path

from bank import forms, views

handler400 = handler403 = handler404 = handler500 = "bank.views.error"


def screen(title, button="", description=""):
    return {
        "template_name": "form.html",
        "extra_context": {"title": title, "button": button, "description": description},
    }


urlpatterns = [
    path("", views.home, name="home"),
    path("signup/", views.signup, name="signup"),
    path(
        "login/",
        views.LimitedLogin.as_view(
            authentication_form=forms.Login,
            **screen("Welcome back", "Log in", "Sign in to your Blood Bank account."),
        ),
        name="login",
    ),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path(
        "recover/",
        views.LimitedReset.as_view(
            form_class=forms.Recovery,
            email_template_name="reset_email.txt",
            subject_template_name="reset_subject.txt",
            **screen(
                "Reset password",
                "Send reset link",
                "Enter the email you used to register.",
            ),
        ),
        name="password_reset",
    ),
    path(
        "recover/sent/",
        auth.PasswordResetDoneView.as_view(
            **screen(
                "Check your email",
                description="If the address matches an active account, a reset link will arrive shortly.",
            )
        ),
        name="password_reset_done",
    ),
    path(
        "recover/<uidb64>/<token>/",
        auth.PasswordResetConfirmView.as_view(
            **screen("Choose password", "Save password")
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset-complete/",
        auth.PasswordResetCompleteView.as_view(
            **screen("Password updated", description="Sign in with your new password.")
        ),
        name="password_reset_complete",
    ),
    path(
        "account/password/",
        auth.PasswordChangeView.as_view(
            success_url="/account/", **screen("Change password", "Update password")
        ),
        name="password_change",
    ),
    path("account/", views.profile, name="profile"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("history/<str:kind>/", views.history, name="history"),
    path("new/<str:kind>/", views.create, name="create"),
    path("record/<int:pk>/", views.record, name="record"),
    path("inventory/", views.inventory, name="inventory"),
    path("inventory/change/", views.adjust, name="adjust"),
    path("people/<str:role>/", views.people, name="people"),
    path("person/<int:pk>/", views.member, name="member"),
    path("person/<int:pk>/access/", views.access, name="access"),
]

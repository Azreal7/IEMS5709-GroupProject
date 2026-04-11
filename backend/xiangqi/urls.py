from django.contrib import admin
from django.urls import path

from game import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/presets/", views.get_presets, name="get-presets"),
    path("api/games/", views.create_game, name="create-game"),
    path("api/games/<int:game_id>/", views.get_game, name="get-game"),
    path("api/games/<int:game_id>/moves/", views.player_move, name="player-move"),
    path("api/games/<int:game_id>/ai-move/", views.ai_move, name="ai-move"),
    path("api/games/<int:game_id>/coach/", views.coach_game, name="coach-game"),
    path("api/games/<int:game_id>/undo/", views.undo_round, name="undo-round"),
]

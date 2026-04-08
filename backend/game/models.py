from django.db import models


class GameSession(models.Model):
    board = models.JSONField()
    turn = models.CharField(max_length=5, default="red")
    status = models.CharField(max_length=20, default="playing")
    winner = models.CharField(max_length=5, blank=True, default="")
    history = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Game {self.id} {self.status}"

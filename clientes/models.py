from django.db import models

class Cliente(models.Model):
    nombre=models.CharField(max_length=50)
    registro=models.DateField(auto_now_add=True)
    email=models.EmailField(max_length=50)
    numero=models.CharField(max_length=10)
    def __str__(self):
        return self.nombre
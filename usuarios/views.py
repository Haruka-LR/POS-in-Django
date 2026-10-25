from django.shortcuts import render, redirect   
from django.http import HttpResponse
def usuario(request, nombre=None):
    if nombre:
        return HttpResponse(f"Hola Bienvenido {nombre}, Que haremos Hoy?")
    else:
        return HttpResponse("Hola Bienvenido, Inicia sesion para ver tu nombre de usuario ")
def registro(request):
    return redirect('/usuario/', )
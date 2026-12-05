from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response
from baseapp.models import Room
from .serializers import RoomSerializer


@api_view(['GET'])
def getRoutes(request):
    routes = [
        'GET /api',
        'GET /api/rooms',
        'GET /api/rooms/:id',
    ]
    return Response(routes)


@api_view(['GET'])
def getRooms(request, pk=None):
    if pk is None:
        rooms = Room.objects.all()
        return Response(RoomSerializer(rooms, many=True).data)
    room = get_object_or_404(Room, id=pk)
    return Response(RoomSerializer(room, many=False).data)
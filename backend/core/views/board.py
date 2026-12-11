from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.views.auth import mutation
from .. import services as s


@api_view(["GET"])
def board(request):
    return Response(s.assignment_board(request.user))


@api_view(["POST"])
@mutation
def board_create(request):
    return s.create_assignment(request.user, request.data)


@api_view(["POST"])
@mutation
def board_save(request, pk):
    return s.save_assignment(request.user, pk, request.data)


@api_view(["POST"])
@mutation
def board_move(request, pk):
    return s.move_assignment(request.user, pk, request.data)


@api_view(["POST"])
@mutation
def board_delete(request, pk):
    s.delete_assignment(request.user, pk)
    return {"ok": True}

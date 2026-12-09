import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from implementations.user import User
from implementations.team import Team
from implementations.project_board import ProjectBoard


def health_check(request):
    return JsonResponse({
        "status": "success",
        "message": "FactWise backend is running",
    })


def _json_error(message, status):
    return JsonResponse({"error": message}, status=status)


def _exception_status(exc):
    message = str(exc)

    if isinstance(exc, TypeError):
        return 400

    if message == "Invalid JSON in request":
        return 400
    if message.startswith("Missing required ") or message.startswith("Missing required field:"):
        return 400

    if message.startswith("Board with id ") and message.endswith(" not found"):
        return 404
    if message.startswith("Task with id ") and message.endswith(" not found"):
        return 404
    if message.startswith("Team with id ") and message.endswith(" does not exist"):
        return 404
    if message.startswith("Team with id ") and message.endswith(" not found"):
        return 404
    if message.startswith("User with id ") and message.endswith(" does not exist"):
        return 404
    if message.startswith("User with id ") and message.endswith(" not found"):
        return 404
    if message.startswith("User with id ") and " is not a member of any team" in message:
        return 404
    if message.startswith("Team '") and " has no board" in message:
        return 404

    if message.startswith("Board with name ") and " already exists " in message:
        return 409
    if message.startswith("Task with title ") and " already exists " in message:
        return 409
    if message.startswith("Board with id ") and message.endswith(" is already closed"):
        return 409
    if message.startswith("Cannot close board ") and " not all tasks are COMPLETE" in message:
        return 409
    if message.startswith("Cannot add task to board ") and " board is not OPEN" in message:
        return 409
    if message.startswith("User with id ") and " belongs to multiple teams" in message:
        return 409
    if message.startswith("Team '") and " has multiple open boards" in message:
        return 409
    if message.startswith("Team '") and " has multiple boards" in message:
        return 409

    if message.startswith("Team with id ") and message.endswith(" not found"):
        return 404
    if message.startswith("Admin user with id ") and message.endswith(" does not exist"):
        return 404
    if message.startswith("User with id ") and message.endswith(" does not exist"):
        return 404
    if message.startswith("User with id ") and message.endswith(" not found"):
        return 404

    if message.startswith("Team with name ") and message.endswith(" already exists"):
        return 409
    if message.startswith("User with name ") and message.endswith(" already exists"):
        return 409
    if message.startswith("User with id ") and " is already a member " in message:
        return 409
    if message.startswith("User with id ") and " is not a member " in message:
        return 409
    if message == "user name cannot be updated":
        return 409

    if message.startswith("Team membership limit of 50"):
        return 422
    if message.startswith("Team '") and " has invalid membership data" in message:
        return 422
    if message.startswith("Membership references nonexistent user id"):
        return 422

    validation_prefixes = (
        "name must be ",
        "display_name must be ",
        "description must be ",
        "title must be ",
        "name and display_name must be ",
        "name and description must be ",
        "title and description must be ",
        "status must be ",
    )
    if message.startswith(validation_prefixes):
        return 422

    return 422


def _call_business_method(
    method,
    request=None,
    path_id=None,
    success_status=200,
    include_payload=True,
):
    try:
        if request is None:
            payload = {}
        else:
            if not request.body:
                payload = {}
            else:
                payload = json.loads(request.body.decode("utf-8"))
                if not isinstance(payload, dict):
                    return _json_error("Request body must be a JSON object", 400)

        if path_id is not None:
            payload["id"] = path_id

        result = method(json.dumps(payload)) if include_payload else method()
        if result is None:
            return JsonResponse({"status": "success"}, status=success_status)
        return JsonResponse(
            json.loads(result),
            status=success_status,
            safe=False,
        )
    except json.JSONDecodeError:
        return _json_error("Invalid JSON in request", 400)
    except UnicodeDecodeError:
        return _json_error("Request body must be valid UTF-8", 400)
    except (TypeError, ValueError) as exc:
        return _json_error(str(exc), _exception_status(exc))
    except (OSError, json.JSONDecodeError) as exc:
        return _json_error("Persistence or response JSON error", 500)


# Local JSON API has no session authentication or CSRF cookie flow. Exemption
# is intentional for this unauthenticated Stage A integration.
@csrf_exempt
def user_collection(request):
    if request.method == "GET":
        return _call_business_method(
            User().list_users,
            include_payload=False,
        )
    if request.method == "POST":
        return _call_business_method(
            User().create_user,
            request,
            success_status=201,
        )
    return _json_error("Method not allowed", 405)


# Local JSON API has no session authentication or CSRF cookie flow.
@csrf_exempt
def user_detail(request, user_id):
    if request.method == "GET":
        return _call_business_method(User().describe_user, path_id=user_id)
    if request.method == "PUT":
        return _call_business_method(
            User().update_user,
            request,
            path_id=user_id,
        )
    return _json_error("Method not allowed", 405)


@require_http_methods(["GET"])
def get_user_teams(request, user_id):
    return _call_business_method(User().get_user_teams, path_id=user_id)


@csrf_exempt
def team_collection(request):
    if request.method == "GET":
        return _call_business_method(
            Team().list_teams,
            include_payload=False,
        )
    if request.method == "POST":
        return _call_business_method(
            Team().create_team,
            request,
            success_status=201,
        )
    return _json_error("Method not allowed", 405)


@csrf_exempt
def team_detail(request, team_id):
    if request.method == "GET":
        return _call_business_method(Team().describe_team, path_id=team_id)
    if request.method == "PUT":
        return _call_business_method(
            Team().update_team,
            request,
            path_id=team_id,
        )
    return _json_error("Method not allowed", 405)


@csrf_exempt
def team_users(request, team_id):
    if request.method == "GET":
        return _call_business_method(Team().list_team_users, path_id=team_id)
    if request.method == "POST":
        return _call_business_method(
            Team().add_users_to_team,
            request,
            path_id=team_id,
        )
    if request.method == "DELETE":
        return _call_business_method(
            Team().remove_users_from_team,
            request,
            path_id=team_id,
        )
    return _json_error("Method not allowed", 405)


@csrf_exempt
def board_collection(request):
    if request.method == "POST":
        return _call_business_method(
            ProjectBoard().create_board,
            request,
            success_status=201,
        )
    return _json_error("Method not allowed", 405)


@csrf_exempt
def board_close(request, board_id):
    if request.method == "POST":
        return _call_business_method(
            ProjectBoard().close_board,
            path_id=board_id,
        )
    return _json_error("Method not allowed", 405)


@csrf_exempt
def task_collection(request):
    if request.method == "POST":
        return _call_business_method(
            ProjectBoard().add_task,
            request,
            success_status=201,
        )
    return _json_error("Method not allowed", 405)


@csrf_exempt
def task_status(request, task_id):
    if request.method == "PUT":
        return _call_business_method(
            ProjectBoard().update_task_status,
            request,
            path_id=task_id,
        )
    return _json_error("Method not allowed", 405)


@require_http_methods(["GET"])
def team_boards(request, team_id):
    return _call_business_method(
        ProjectBoard().list_boards,
        path_id=team_id,
    )


@csrf_exempt
def board_export(request, board_id):
    if request.method == "POST":
        return _call_business_method(
            ProjectBoard().export_board,
            path_id=board_id,
        )
    return _json_error("Method not allowed", 405)

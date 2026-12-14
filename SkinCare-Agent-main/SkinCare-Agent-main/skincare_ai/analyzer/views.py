import json
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from . import ai_service


def home(request):
    """Render the landing page for AI SkinCare Advisor."""
    return render(request, 'analyzer/home.html')


@csrf_exempt
def upload(request):
    """Handle image upload, camera capture, and skin intake questionnaire."""
    if request.method == 'POST':
        skin_type = request.POST.get('skin_type', 'combination')
        concerns = request.POST.getlist('concerns')
        image_data = request.POST.get('image_data', '')

        # Analyze skin and build tailored recommendations specifically for these concerns
        guidance = ai_service.analyze_skin_and_recommend(
            image_data_uri=image_data,
            skin_type=skin_type,
            concerns=concerns
        )

        # STRICT VALIDATION: If no face detected or image is too dark/black, reject and show error!
        if guidance.get('error'):
            return render(request, 'analyzer/upload.html', {
                'error_message': guidance.get('message', 'No face was detected in this photo. Please upload a clear photo of your face in proper lighting.'),
                'skin_type': skin_type,
                'concerns': concerns,
            })

        formatted_concerns = [c.replace('_', ' ') for c in concerns]

        return render(request, 'analyzer/result.html', {
            'skin_type': skin_type,
            'concerns': formatted_concerns,
            'image_data': image_data,
            'analysis': guidance.get('analysis', {}),
            'products': guidance.get('products', []),
            'overlays': guidance.get('overlays', {}),
            'blemish_spots': guidance.get('blemish_spots', []),
            'food_tips': guidance.get('food_tips', {}),
        })

    return render(request, 'analyzer/upload.html')


@csrf_exempt
def api_dashboard(request):
    """
    Admin API Inspection Dashboard & JSON API Endpoint.
    - GET /api/ -> Renders visual inspector dashboard (or JSON if requested)
    - POST /api/ -> Direct REST API endpoint returning analysis JSON
    """
    # 1. Handle direct POST API requests
    if request.method == 'POST':
        try:
            if request.content_type == 'application/json':
                body = json.loads(request.body.decode('utf-8'))
                image_data = body.get('image_data', '')
                skin_type = body.get('skin_type', 'combination')
                concerns = body.get('concerns', [])
            else:
                image_data = request.POST.get('image_data', '')
                skin_type = request.POST.get('skin_type', 'combination')
                concerns = request.POST.getlist('concerns') or request.POST.get('concerns', '').split(',')

            guidance = ai_service.analyze_skin_and_recommend(
                image_data_uri=image_data,
                skin_type=skin_type,
                concerns=concerns
            )
            return JsonResponse(guidance, json_dumps_params={'indent': 2})
        except Exception as e:
            return JsonResponse({"error": "api_error", "message": str(e)}, status=400)

    # 2. Handle GET requests
    # If ?format=json or Accept: application/json, return telemetry as JSON
    if request.GET.get('format') == 'json' or 'application/json' in request.headers.get('Accept', ''):
        return JsonResponse(ai_service.get_api_status(), json_dumps_params={'indent': 2})

    # Otherwise render interactive visual admin inspector
    telemetry = ai_service.get_api_status()
    return render(request, 'analyzer/api_dashboard.html', {
        'status': telemetry,
    })

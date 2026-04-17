"""
Custom exception handler for consistent error responses.

All errors follow the format:
    { "detail": "message", "code": "error_code" }
"""

from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """
    Returns responses in the format: { "detail": "message", "code": "error_code" }
    """
    response = exception_handler(exc, context)

    if response is not None:
        custom_data = {}

        # Handle validation errors (dict of field errors)
        if isinstance(response.data, dict):
            # If it already has 'detail', use it
            if "detail" in response.data:
                detail = response.data["detail"]
                # SimpleJWT and DRF sometimes return ErrorDetail objects
                custom_data["detail"] = str(detail)
                custom_data["code"] = getattr(detail, "code", "error")
            else:
                # Flatten field validation errors into a readable message
                messages = []
                for field, errors in response.data.items():
                    if isinstance(errors, list):
                        for error in errors:
                            messages.append(f"{field}: {str(error)}")
                    else:
                        messages.append(f"{field}: {str(errors)}")
                custom_data["detail"] = "; ".join(messages)
                custom_data["code"] = "validation_error"
        elif isinstance(response.data, list):
            custom_data["detail"] = "; ".join(str(e) for e in response.data)
            custom_data["code"] = "error"
        else:
            custom_data["detail"] = str(response.data)
            custom_data["code"] = "error"

        response.data = custom_data

    return response

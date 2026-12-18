from flask import request

from libs.CloudinaryFileUpload import CloudinaryFileUpload
from libs.ResponseLib import ApiError, success_response


def upload_image():
    file = request.files.get("file")
    if file is None:
        raise ApiError(400, "Pick a picture to upload.", {"file": "Required."})
    data = file.read(11 * 1024 * 1024)
    result = CloudinaryFileUpload().upload(file.filename or "image", (file.mimetype or "").lower(), data)
    return success_response(result, 201, "Picture uploaded.")

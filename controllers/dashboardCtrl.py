from flask import Blueprint, request

from libs.AuthLib import admin_required
from libs.DashboardModel import DashboardModel
from libs.ResponseLib import success_response
from utils.validation_util import to_int

dashboard = Blueprint('dashboard', __name__, url_prefix='/dashboard')


@dashboard.get('/get_dashboard')
@admin_required
def get_dashboard():
    days = max(1, min(366, to_int(request.args.get("days"), 30) or 30))
    low = max(0, min(1000, to_int(request.args.get("low_stock"), 5)))
    return success_response(DashboardModel().get_dashboard(days, low))

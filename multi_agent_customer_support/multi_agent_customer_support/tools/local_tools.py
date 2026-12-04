from langchain_core.tools import tool
from tools.json_reader import read_faq


@tool
def mobile_application_tool() -> str:
    """Read mobile app FAQs for Android/iOS, installation, crashes, push notifications and mobile login."""
    return read_faq('mobile_faq.json')


@tool
def web_application_tool() -> str:
    """Read web app FAQs for browser login, video playback, website errors and browser compatibility."""
    return read_faq('web_faq.json')

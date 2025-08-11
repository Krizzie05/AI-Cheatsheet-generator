import os
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

# This scope allows the app to create files in the user's Google Drive.
SCOPES = ["https://www.googleapis.com/auth/drive.file"]

def get_drive_service():
    """
    Authenticates with the Google Drive API and returns a service object.
    Handles the OAuth 2.0 flow and stores/refreshes tokens.
    """
    creds = None
    # The file token.json stores the user's access and refresh tokens.
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            # Make sure you have the 'credentials.json' file from Google Cloud Console
            if not os.path.exists("credentials.json"):
                raise FileNotFoundError(
                    "Error: 'credentials.json' not found. "
                    "Please follow the setup instructions to download it from the Google Cloud Console."
                )
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        
        # Save the credentials for the next run
        with open("token.json", "w") as token:
            token.write(creds.to_json())
            
    try:
        service = build("drive", "v3", credentials=creds)
        return service
    except HttpError as error:
        print(f"An error occurred while building the Drive service: {error}")
        return None

def upload_file_to_drive(file_path: str) -> str:
    """
    Uploads a file to Google Drive and returns a success message.
    This function will be used as a tool by the LangGraph agent.
    
    :param file_path: The local path of the file to upload.
    :return: A string confirming the upload or an error message.
    """
    if not os.path.exists(file_path):
        return f"Error: The file '{file_path}' does not exist."

    service = get_drive_service()
    if not service:
        return "Error: Could not connect to Google Drive."

    try:
        file_metadata = {"name": os.path.basename(file_path)}
        media = MediaFileUpload(file_path, mimetype="application/pdf")
        
        file = service.files().create(body=file_metadata, media_body=media, fields="id, webViewLink").execute()
        
        print(f"File ID: {file.get('id')}")
        print(f"View Link: {file.get('webViewLink')}")
        return f"File '{os.path.basename(file_path)}' uploaded successfully to Google Drive. Link: {file.get('webViewLink')}"

    except HttpError as error:
        return f"An error occurred during file upload: {error}"

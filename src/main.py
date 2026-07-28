import os
from google.cloud import bigquery
from google.oauth2 import service_account
from google import genai
import google.auth
import urllib.parse
import requests
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
from email.utils import formataddr
from googleapiclient.discovery import build
from datetime import datetime, timedelta

# To load credentials for local development and test
load_dotenv()


# Function to get the tasks from bigquery
def get_tasks():
   
    # bigquery table details
    project_id = os.getenv('BIGQUERY_PROJECT_ID')
    dataset_id = os.getenv('BIGQUERY_DATASET_ID')
    table_id = os.getenv('BIGQUERY_TABLE_ID')

    # bigquery scopes
    # need to add these so bigquery can access google sheet, as our table source is from gsheet
    scopes = [
        "https://www.googleapis.com/auth/bigquery"
        , "https://www.googleapis.com/auth/drive"
        , "https://www.googleapis.com/auth/spreadsheets"
    ]

    # bigquery credentials
    bigq_credentials_file = os.getenv('BIGQUERY_CREDENTIALS')
    

    credential_path = None
    if bigq_credentials_file:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        credential_path = os.path.join(base_dir, bigq_credentials_file)

    # For local dev environment in vscode
    if credential_path and os.path.exists(credential_path):
        # final credentials to be injected when the system do the query
        bigq_credentials = service_account.Credentials.from_service_account_file(credential_path, scopes=scopes)

        # bigquery client
        bigq_client = bigquery.Client(project=project_id, credentials=bigq_credentials)
    
    # For prod environment in google cloud run
    else:
        credentials, project_id = google.auth.default(scopes=scopes)

        # bigquery client
        bigq_client = bigquery.Client(project=project_id, credentials=credentials)

    # query
    query = f"""
        with upcoming_ktb_dates as (
            select
                ktb_date
            from {project_id}.{dataset_id}.{table_id}
            where
                status != 'Done'
            group by 1
        )

        select *
        from {project_id}.{dataset_id}.{table_id}
        where
            status != 'Done'
            and ktb_date = (select min(ktb_date) from upcoming_ktb_dates)
    """

    # to pull the tasks data from bigquery table
    query_job = bigq_client.query(query)
    rows = query_job.result()

    # compile all tasks
    tasks = []
    for row in rows:
        tasks.append({
            'pic_name': row['pic']
            , 'pic_email': row['pic_email']
            , 'task_name': row['task']
            , 'deadline': row['task_deadline_date']
            , 'status': row['status']
            , 'ktb_date': row['ktb_date']
        })
    
    # To get the KTB date (will be used for email's subject later)
    unique_ktb_dates = {task['ktb_date'] for task in tasks}
    unique_ktb_dates = sorted(list(unique_ktb_dates))
    ktb_dates_for_email = [date.strftime('%d %B %Y') for date in unique_ktb_dates]
    ktb_dates_for_email = ', '.join(ktb_dates_for_email)

    return tasks, ktb_dates_for_email


# Function to activate gemini and make a message based on the list of tasks that we got from query earlier
def generate_ai_reminder(tasks):

    # Activate Google Gen AI client (to use Gemini later)
    ai_client = genai.Client(api_key=os.getenv('GEN_AI_API_KEY'))

    # Prompt for the AI agent
    prompt = f"""
    You are a group coordinator that reminds each person of their own tasks. Draft a short, conversational 
    whatsapp reminder.

    Here is the list of tasks that need a reminder today:
    {tasks}

    Requirements:
    - Keep it very brief (maximum 3-4 sentences)
    - Tone: Helpful and kind peer

    Output format:
    - Begin by saying Hi all or Hello all in cheerful tone and give a wave emoji
    - After that, enter a newline and open with saying a sentence about the message, e.g. Here's the summary of uncomplete tasks
    - For each person, state these things in its own bullet points
    -- Task name, Current Task Status, and Deadline
    - If there are more than 1 tasks that have same PIC, do not combine them. Re-state the PIC name. 
    - Add a closing sentence, to support and encourage in a friendly tone. Please also add strong and fire emojis.
    - After that, remind all to fill their task in this link https://bit.ly/task-list-pktb
    - Enter 3 newlines and close with saying "Thank You!" and add a thankful emoji
    - Please comply to these output formats.

    Output template:
    Opening 
    
    PIC Name (No need to bold the name and no need to have 2 newlines between the PIC name and the bullet points)
    - Task Name (straightly state the Task Name)
    - Current Status: the Current Status
    - Deadline: the deadline

    Closing
    """

    # To get the Gemini response
    response = ai_client.models.generate_content(
        model = 'gemini-2.5-flash'
        , contents = prompt
    )

    return response.text


# Function to send email
def send_email(receiver_email_addresses, subject, body):

    smtp_server = os.getenv('SMTP_SERVER')
    smtp_port = int(os.getenv('SMTP_PORT'))
    sender_email_address = os.getenv('SENDER_EMAIL_ADDRESS')
    sender_email_password = os.getenv('SENDER_EMAIL_PASSWORD')

    receiver_email_addresses = receiver_email_addresses.split(',')
    
    msg = MIMEMultipart()
    msg['From'] = formataddr(('KTB Reminder', sender_email_address))
    msg['To'] = ', '.join(receiver_email_addresses)
    msg['Subject'] = subject

    msg.attach(MIMEText(body, 'plain'))

    with smtplib.SMTP_SSL(smtp_server, smtp_port) as server:
        server.login(sender_email_address, sender_email_password)
        server.sendmail(
            from_addr = sender_email_address
            , to_addrs = receiver_email_addresses
            , msg = msg.as_string()
        )


# Function to add calendar
def add_calendar_event(ktb_date, tasks):

    # Calendar scope for google cloud
    scopes = ['https://www.googleapis.com/auth/calendar']

    # bigquery credentials
    bigq_credentials_file = os.getenv('BIGQUERY_CREDENTIALS')

    credential_path = None
    if bigq_credentials_file:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        credential_path = os.path.join(base_dir, bigq_credentials_file)

    # For local dev environment in vscode
    if credential_path and os.path.exists(credential_path):
        # final credentials to be injected when the system do the query
        bigq_credentials = service_account.Credentials.from_service_account_file(credential_path, scopes=scopes)

        # bigquery client
        calendar_service = build('calendar', 'v3', credentials=bigq_credentials)
    
    # For prod environment in google cloud run
    else:
        credentials, project_id = google.auth.default(scopes=scopes)

        # bigquery client
        calendar_service = build('calendar', 'v3', credentials=credentials)
    
    for task in tasks:

        # Create the variables for task's details
        summary = f'Tasks for Upcoming KTB {ktb_date} - {task['task_name']}'
        start_date_str = task['deadline'].strftime('%Y-%m-%d')
        end_date = task['deadline'] + timedelta(days=1)
        end_date_str = end_date.strftime('%Y-%m-%d')

        # To check if the task already has a calender
        events_list = calendar_service.events().list(
            calendarId = os.getenv('CALENDAR_ID')
            , timeMin = f'{start_date_str}T00:00:00Z'
            , timeMax = f'{end_date_str}T00:00:00Z'
            , singleEvents=True
        ).execute()

        existing_events = events_list.get('items', [])

        duplicate = False
        for event in existing_events:
            # print(event)
            if event.get('summary') == summary:
                duplicate = True
                break
        
        # If the task already has a calendar, then no need to create another calendar
        if duplicate == True:
            print(f'Skip creating {summary}, as the event already exists on this day.')

        # If not, then proceed to create the calendar
        else:
            print(f'Creating {summary}')
            event_body = {
                'summary': summary
                , 'start': {'date': start_date_str}
                , 'end': {'date': end_date_str}
                , 'description': (
                    f"<b>PIC:</b> {task['pic_name']} ({task['pic_email']})\n"
                    f"<b>Deadline:</b> {start_date_str}\n\n"
                    "<i>This task is automatically generated.</i>"
                )
                # , 'attendees': [{'email': pic_email}]
            }
            # print(event_body)
            calendar_service.events().insert(calendarId=os.getenv('CALENDAR_ID'), body=event_body).execute()
    

# Function to run the overall pipeline
def run_pipeline():

    try:
        # Get the tasks
        tasks, ktb_date = get_tasks()

        # Get the AI message
        ai_message = generate_ai_reminder(tasks)

        recipient_list = os.getenv('RECIPIENT_EMAIL_LIST')
        subject = f'Tasks Reminder for Upcoming KTB - {ktb_date}'
        send_email(recipient_list, subject, ai_message)

        # Create calendar
        add_calendar_event(ktb_date, tasks)

        return "Pipeline executed and email sent successfully!", 200
    
    except Exception as e:
        print(f'Error encountered: {str(e)}')
        return f'Error encountered: {str(e)}', 500


if __name__ == "__main__":
    run = run_pipeline()
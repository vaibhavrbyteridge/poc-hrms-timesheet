"""Test Jira API access and diagnose issues."""
import asyncio
import base64
import httpx
from app.config import get_settings

async def check_jira_access():
    settings = get_settings()
    base_url = settings.jira_base_url.rstrip('/')
    
    email = settings.jira_user_email
    token = settings.jira_api_token
    auth_tuple = (email, token)
    
    print(f"Base URL: {base_url}")
    print(f"Email: {email}")
    
    async with httpx.AsyncClient(timeout=15) as client:
        # Search by explicit email
        print('\n--- Search by explicit email ---')
        url = f'{base_url}/rest/api/3/search/jql'
        jql = f'assignee = "{email}" ORDER BY updated DESC'
        params = {'jql': jql, 'maxResults': 10, 'fields': 'summary,status,assignee'}
        resp = await client.get(url, params=params, auth=auth_tuple)
        print(f"JQL: {jql}")
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200:
            data = resp.json()
            print(f"Total issues: {data.get('total', 0)}")
            for issue in data.get('issues', []):
                key = issue.get('key')
                fields = issue.get('fields', {})
                summary = fields.get('summary', '')[:50]
                status = fields.get('status', {}).get('name', 'Unknown')
                print(f"  {key}: {summary} (status: {status})")
        else:
            print(f'Response: {resp.text[:300]}')
        
        # Search ALL issues in any project (not just assigned)
        print('\n--- Search ALL issues (any status) ---')
        jql = 'status != "" ORDER BY updated DESC'
        params = {'jql': jql, 'maxResults': 10, 'fields': 'summary,status,assignee,project'}
        resp = await client.get(url, params=params, auth=auth_tuple)
        print(f"JQL: {jql}")
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200:
            data = resp.json()
            print(f"Total issues in Jira instance: {data.get('total', 0)}")
            for issue in data.get('issues', []):
                key = issue.get('key')
                fields = issue.get('fields', {})
                summary = fields.get('summary', '')[:40]
                status = fields.get('status', {}).get('name', 'Unknown')
                project = fields.get('project', {}).get('name', 'Unknown')
                assignee = fields.get('assignee')
                assignee_name = assignee.get('displayName', 'Unassigned') if assignee else 'Unassigned'
                print(f"  {key}: {summary}... ({project}, {status}, {assignee_name})")
        else:
            print(f'Response: {resp.text[:300]}')

if __name__ == "__main__":
    asyncio.run(check_jira_access())

from mcp.server.fastmcp import FastMCP
import pandas as pd
import os
import json
from typing import Dict, Optional

# Initialize MCP server
mcp = FastMCP("User Profile MCP Server")

# Path to the CSV file
CSV_FILE_PATH = os.path.join(os.path.dirname(__file__), "data", "UserProfile.csv")

def load_user_profiles() -> pd.DataFrame:
    """Load user profiles from CSV file"""
    try:
        if not os.path.exists(CSV_FILE_PATH):
            return pd.DataFrame()
        return pd.read_csv(CSV_FILE_PATH)
    except Exception as e:
        print(f"Error loading CSV file: {e}")
        return pd.DataFrame()

def get_unique_users() -> pd.DataFrame:
    """Get unique users by aggregating multiple rows per user_id"""
    try:
        df = load_user_profiles()
        if df.empty:
            return pd.DataFrame()
        
        # Group by user_id and aggregate the data
        unique_users = df.groupby('user_id').agg({
            'name': 'first',
            'id_document_country': 'first',
            'id_document_type': 'first', 
            'id_document_value': 'first',
            'services': lambda x: ','.join(x.unique()),
            'type': lambda x: ','.join(x.unique()),
            'role': 'first',
            'group_ids': lambda x: ','.join(x.dropna().unique()),
            'frienly_name': lambda x: ','.join(x.dropna().unique())
        }).reset_index()
        
        # Get email and phone from identity_id where type is email or phone_number
        email_phone = df[df['type'].isin(['email', 'phone_number'])].groupby('user_id').agg({
            'identity_id': lambda x: list(x),
            'type': lambda x: list(x)
        }).reset_index()
        
        # Merge email and phone data
        for idx, row in email_phone.iterrows():
            user_id = row['user_id']
            identities = row['identity_id']
            types = row['type']
            
            email = None
            phone = None
            
            for i, identity_type in enumerate(types):
                if identity_type == 'email':
                    email = identities[i]
                elif identity_type == 'phone_number':
                    phone = identities[i]
            
            # Update the unique_users dataframe
            mask = unique_users['user_id'] == user_id
            if email:
                unique_users.loc[mask, 'email'] = email
            if phone:
                unique_users.loc[mask, 'phone'] = phone
        
        return unique_users
        
    except Exception as e:
        print(f"Error processing unique users: {e}")
        return pd.DataFrame()

def get_complete_user_profile(user_id: str) -> Dict:
    """Get complete user profile by user_id in the new format"""
    try:
        df = load_user_profiles()
        
        if df.empty:
            return {"error": "No user profile data found or CSV file not accessible"}
        
        # Find all rows for this user
        user_rows = df[df['user_id'] == user_id]
        
        if user_rows.empty:
            return {"error": f"User with ID {user_id} not found"}
        
        # Get basic user info from first row
        first_row = user_rows.iloc[0]
        
        # Build identities array
        identities = []
        for _, row in user_rows.iterrows():
            identity = {
                "services": row['services'].split(',') if pd.notna(row['services']) else [],
                "roles": [row['role']] if pd.notna(row['role']) else [],
                "id": str(row['identity_id']),
                "type": row['type']
            }
            
            # Add group_ids if present
            if pd.notna(row['group_ids']) and row['group_ids']:
                identity["group_ids"] = [row['group_ids']]
            
            identities.append(identity)
        
        # Return profile
        return {
            "id": user_id,
            "name": first_row['name'],
            "id_document": {
                "value": str(first_row['id_document_value']),
                "country": first_row['id_document_country'],
                "type": first_row['id_document_type']
            },
            "identities": identities
        }
        
    except Exception as e:
        return {"error": f"Error retrieving user profile: {str(e)}"}

@mcp.tool()
def get_user_profile_by_id(user_id: str) -> Dict:
    """
    Get a complete user profile by user ID (UUID format).
    
    Args:
        user_id: The UUID of the user to retrieve
    
    Returns:
        Complete user profile dictionary or error message
    """
    return get_complete_user_profile(user_id)

@mcp.tool()
def get_user_profile_by_id_document_value(id_document_value: str) -> Dict:
    """
    Get a complete user profile by ID document value (e.g., CPF).
    
    Args:
        id_document_value: The ID document value (e.g., CPF number)
    
    Returns:
        Complete user profile dictionary or error message
    """
    try:
        df = get_unique_users()
        
        if df.empty:
            return {"error": "No user profile data found or CSV file not accessible"}
        
        # Find user by ID document value
        user_profile = df[df['id_document_value'].astype(str) == str(id_document_value)]
        
        if user_profile.empty:
            return {"error": f"User with ID document value {id_document_value} not found"}
        
        user_id = user_profile.iloc[0]['user_id']
        return get_complete_user_profile(user_id)
        
    except Exception as e:
        return {"error": f"Error retrieving user profile: {str(e)}"}

@mcp.tool()
def get_user_profile_by_phone_number(phone_number: str) -> Dict:
    """
    Get a complete user profile by phone number (identity_id where type is phone_number).
    
    Args:
        phone_number: The phone number to search for
    
    Returns:
        Complete user profile dictionary or error message
    """
    try:
        df = get_unique_users()
        
        if df.empty:
            return {"error": "No user profile data found or CSV file not accessible"}
        
        # Find user by phone number
        user_profile = df[df['phone'] == phone_number]
        
        if user_profile.empty:
            return {"error": f"User with phone number {phone_number} not found"}
        
        user_id = user_profile.iloc[0]['user_id']
        return get_complete_user_profile(user_id)
        
    except Exception as e:
        return {"error": f"Error retrieving user profile: {str(e)}"}

@mcp.resource("user://profile/{key_type}/{key_value}")
def user_profile_resource(key_type: str, key_value: str) -> str:
    """
    Resource to get user profile information by one of three possible keys.
    
    Args:
        key_type: One of 'id', 'id_document_value', or 'phone_number'
        key_value: The value corresponding to the key type
    
    Returns:
        Formatted user profile information
    """
    try:
        profile = None
        
        if key_type == "id":
            profile = get_user_profile_by_id(key_value)
        elif key_type == "id_document_value":
            profile = get_user_profile_by_id_document_value(key_value)
        elif key_type == "phone_number":
            profile = get_user_profile_by_phone_number(key_value)
        else:
            return f"Error: Invalid key_type '{key_type}'. Must be one of: 'id', 'id_document_value', 'phone_number'"
        
        if "error" in profile:
            return f"Error: {profile['error']}"
        
        # Format the profile for display
        return json.dumps(profile, indent=2, ensure_ascii=False)
        
    except Exception as e:
        return f"Error retrieving user profile: {str(e)}"

if __name__ == "__main__":
    mcp.run(transport="stdio")

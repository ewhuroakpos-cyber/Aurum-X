# Google OAuth Setup Guide for AurumX

## 🚀 Quick Setup

### 1. Create Google OAuth Credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the Google+ API:
   - Go to "APIs & Services" > "Library"
   - Search for "Google+ API" and enable it
4. Create OAuth 2.0 credentials:
   - Go to "APIs & Services" > "Credentials"
   - Click "Create Credentials" > "OAuth 2.0 Client IDs"
   - Choose "Web application"
   - Add these Authorized redirect URIs:
     - `http://localhost:8000/accounts/google/login/callback/`
     - `http://127.0.0.1:8000/accounts/google/login/callback/`

### 2. Configure AurumX

Run this command with your Google OAuth credentials:

```bash
python manage.py setup_google_oauth --client-id YOUR_CLIENT_ID --client-secret YOUR_CLIENT_SECRET
```

**Demo Setup (Already Configured):**
For testing purposes, demo credentials are already set up. The Google OAuth buttons will work, but you'll need real Google credentials for production.

### 3. Test the Integration

1. Start the Django server: `python manage.py runserver`
2. Go to: http://localhost:8000/auth/signup/
3. Click "Sign up with Google"
4. Complete the Google OAuth flow

## 🔧 Manual Configuration (Alternative)

If you prefer to configure manually:

1. Go to Django Admin: http://localhost:8000/admin/
2. Navigate to "Sites" and ensure you have a site with domain `localhost:8000`
3. Go to "Social Applications" and create a new Google OAuth app:
   - Provider: `google`
   - Name: `AurumX Google OAuth`
   - Client ID: Your Google Client ID
   - Secret: Your Google Client Secret
   - Sites: Add your localhost site

## 🎯 Features

✅ **Google Sign-Up**: Users can create accounts using Google  
✅ **Google Sign-In**: Users can sign in with existing Google accounts  
✅ **Profile Sync**: Automatically syncs Google profile data (name, email)  
✅ **Secure Redirect**: Redirects to dashboard after successful authentication  
✅ **Custom Adapters**: Handles user creation and redirects properly  

## 🔒 Security Notes

- Google OAuth tokens are handled securely by django-allauth
- User passwords are not stored for Google-authenticated users
- All OAuth flows use HTTPS in production
- Redirect URIs are validated by Google

## 🚨 Troubleshooting

### Common Issues:

1. **"Invalid redirect URI"**: Make sure your redirect URIs in Google Console match exactly
2. **"Access blocked"**: Check that Google+ API is enabled
3. **"Client ID not found"**: Verify your Client ID and Secret are correct

### Debug Mode:
Set `DEBUG = True` in settings.py to see detailed error messages.

## 📱 Production Setup

For production deployment:

1. Update redirect URIs to your production domain
2. Set `DEBUG = False` in settings.py
3. Use environment variables for Client ID and Secret:
   ```python
   import os
   GOOGLE_OAUTH2_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID')
   GOOGLE_OAUTH2_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET')
   ```

## 🎉 Success!

Once configured, users can:
- Sign up with Google on the registration page
- Sign in with Google on the login page  
- Access the AurumX dashboard seamlessly
- Have their profile automatically populated with Google data

Your Google OAuth integration is now fully functional! 🚀

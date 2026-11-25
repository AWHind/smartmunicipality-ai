import type { AuthError } from '@supabase/supabase-js'

export function getSignInErrorMessage(error: AuthError) {
  const message = error.message.toLowerCase()

  if (error.status === 429) {
    return 'Too many attempts. Wait a little while and try again.'
  }
  if (error.code === 'email_not_confirmed' || message.includes('email not confirmed')) {
    return 'Confirm your email using the link we sent before signing in.'
  }
  if (
    error.code === 'invalid_credentials' ||
    message.includes('invalid login credentials') ||
    message.includes('invalid credentials')
  ) {
    return 'Email or password is incorrect.'
  }

  return 'We could not sign you in. Please try again.'
}

export function getSignUpErrorMessage(error: AuthError) {
  if (error.status === 429) {
    return 'Too many sign-up attempts. Wait a little while and try again.'
  }
  if (error.code === 'weak_password') {
    return 'Choose a stronger password with at least 8 characters.'
  }
  if (error.code === 'email_address_invalid') {
    return 'Enter a valid email address.'
  }

  return 'We could not create the account. Check the fields and try again.'
}

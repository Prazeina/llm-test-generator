# Test Plan: Password Reset via Email

## Requirement

As a user, I can reset my password using a link emailed to my registered email address.

Acceptance criteria:
- Users can request a password reset from the login page.
- Reset links expire after 30 minutes.
- Reset links can only be used once.
- Unknown email addresses should not reveal whether an account exists.
- New passwords must meet the application's password complexity rules.

## Scenarios

1. Positive - Valid Email and Password
2. Negative - Invalid Email Format
3. Edge - Registered User with Password Reset Request
4. Security - Unknown Email Address (No Account)
5. Security - New Password Does Not Meet Complexity Rules
6. Negative - Expired Reset Link
7. Negative - Used Reset Link

## Test Cases

### Positive

#### TC001: Positive - Valid Email and Password

**Steps**

1. Navigate to the login page and click on 'Forgot Password' button.
2. Enter a valid email address (e.g. user@example.com) in the reset link request form.
3. Click on the 'Submit' button to send the password reset request.
4. Check the registered email address for the password reset link from the application.

**Expected**

- The password reset link is sent successfully within a few minutes to the provided email address.
- The password reset link can be used to change the user's password by clicking on it and entering a new password that meets the complexity rules of the application.

### Negative

#### Test Case: Negative Password Reset with Invalid Email Format

**Steps**

1. As a registered user, navigate to the login page and click on 'Forgot Password'.
2. Enter an invalid email address (e.g., @example.com) in the reset link request form.
3. Click on the 'Reset Link' button.

**Expected**

- The application should not reveal whether an account exists with the provided email address.
- An error message indicating that the email address is invalid or in incorrect format should be displayed.
- After entering an invalid email address, a password reset link should not be sent to any email address.

#### Reset Password with Expired Link

**Steps**

1. Open a web browser and navigate to the login page.
2. Click on the 'Forgot Password' link.
3. Enter a registered email address in the input field.
4. Submit the form. A password reset link should be emailed to the provided email address within seconds.
5. Wait for more than 30 minutes, allowing the link to expire.

**Expected**

- The expired link is presented on screen when clicked.
- Upon clicking the expired link, a clear error message stating that the link has expired should appear, such as 'Reset Link Expired. Please request a new reset link.'
- The application does not allow password reset using an expired link.
- Upon submitting a new password with the expired link, the system correctly informs that the link is invalid.

#### Test Case: Negative - Used Reset Link

**Steps**

1. Log in to the application as a registered user.
2. Request a password reset from the login page and obtain the reset link via email.
3. Immediately use the reset link to change the password.
4. Try to use the same reset link again, by attempting to change the password using it.

**Expected**

- The initial password reset request is successful and an email with a valid reset link is sent to the user's registered email address.
- When trying to use the reset link for the second time, an error message should be displayed indicating that the link has already been used.

### Edge

#### Edge - Registered User with Password Reset Request

**Steps**

1. Log in to the application using a registered user account.
2. Navigate to the login page and click on the 'Forgot Password' link.
3. Enter an email address associated with the registered user account into the input field.
4. Click on the 'Reset Password' button.
5. Check that an email is sent to the registered email address within 30 seconds of submitting the reset request.

**Expected**

- The email contains a valid password reset link with a unique token.
- The email does not contain any information about account existence or validity.
- Attempting to use the password reset link more than once should result in an error message indicating that the link has already been used.

### Security

#### Test Case: Security - Unknown Email Address (No Account)

**Steps**

1. Open the login page and click on 'Forgot Password'
2. Enter an email address that is not registered with our application in the input field for email address.
3. Click on the 'Reset Password' button. We expect no confirmation of account existence or any hints related to it.

**Expected**

- The system does not acknowledge if an account exists for the provided email address.
- The application should neither confirm nor deny the existence of an account associated with that email address, maintaining user privacy.
- No password reset link is sent to the entered email address.

#### Test Case: Security - New Password Does Not Meet Complexity Rules

**Steps**

1. Log in to the application with valid credentials
2. Navigate to the login page and click on 'Forgot password'
3. Enter a registered email address in the input field
4. Submit the form and verify that an email is sent to the provided email address containing a password reset link
5. Return to the login page and enter the received password reset link in the designated field
6. Create a new password using the following invalid combination: 'abc123' (does not meet the required minimum length of 8 characters)
7. Attempt to submit the form with the newly created password

**Expected**

- After submitting the form with the invalid password, an error message should be displayed indicating that the new password does not meet the complexity rules.
- The application should prevent the submission of the form and not allow further action on the password reset request.
- The account remains in a state where the password reset process can be resumed at any time without loss of functionality

## Critic Review

Coverage score: 8/10

### Missing Areas

- User not logged in when requesting password reset
- Password reset link expiration timer on client-side

### Weak Cases

- Test Case: Negative Password Reset with Invalid Email Format: Steps 4-6 are not clear about what to expect when clicking the 'Reset Link' button.
- Edge - Registered User with Password Reset Request: Expected outcome 3 is incomplete and should specify that an error message should be displayed indicating that the link has already been used.
- Test Case: Security - Unknown Email Address (No Account): Expected outcome is too vague and could be interpreted in multiple ways. More specific expected behavior is required.

### Recommendations

- Add test case to verify password reset link expiration timer on client-side
- Consider adding a test case for the edge case where a user requests multiple password resets before changing their password

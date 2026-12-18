"""EventFlow - Public RSVP Page for Guests."""
import gradio as gr
import requests
from typing import Tuple

# API Configuration
API_URL = "http://localhost:8000"

# Custom CSS
custom_css = """
.gradio-container {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    max-width: 600px !important;
}
.rsvp-card {
    padding: 20px;
    border-radius: 12px;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    margin: 20px 0;
}
"""


def load_guest_info(rsvp_token: str) -> Tuple[str, str, str, str, str]:
    """Load guest information using RSVP token."""
    if not rsvp_token or len(rsvp_token) < 10:
        return " Invalid RSVP link", "", "", "", ""

    try:
        response = requests.get(f"{API_URL}/guests/rsvp/{rsvp_token}", timeout=5)

        if response.status_code == 200:
            guest = response.json()

            welcome_msg = f"""#  You're Invited!

**Dear {guest['first_name']} {guest.get('last_name', '')}**,

You've been invited to join us for a special event!
"""

            guest_info = f"""### Your Invitation Details

**Category:** {guest['category'].title()}
**Plus Ones Allowed:** {guest['plus_ones_allowed']}
**Current RSVP Status:** {guest['rsvp_status'].title()}
"""

            current_dietary = guest.get('dietary_restrictions', '')
            current_notes = guest.get('notes', '')
            current_plus_ones = guest.get('plus_ones_confirmed', 0)

            return (
                welcome_msg,
                guest_info,
                current_dietary if current_dietary else "",
                current_notes if current_notes else "",
                current_plus_ones
            )
        elif response.status_code == 404:
            return " Invalid RSVP link. Please check your invitation email.", "", "", "", ""
        else:
            return f" Error: {response.json().get('detail', 'Unknown error')}", "", "", "", ""

    except requests.exceptions.ConnectionError:
        return " Cannot connect to the server. Please try again later.", "", "", "", ""
    except Exception as e:
        return f" Error: {str(e)}", "", "", "", ""


def submit_rsvp(rsvp_token: str, status: str, plus_ones: int, dietary: str, notes: str) -> str:
    """Submit RSVP response."""
    if not rsvp_token:
        return " Invalid RSVP link"

    if not status:
        return " Please select your RSVP status"

    try:
        response = requests.post(
            f"{API_URL}/guests/rsvp/{rsvp_token}",
            json={
                "rsvp_status": status,
                "plus_ones_confirmed": int(plus_ones) if plus_ones else 0,
                "dietary_restrictions": dietary if dietary else None,
                "notes": notes if notes else None
            },
            timeout=5
        )

        if response.status_code == 200:
            data = response.json()

            if status == "confirmed":
                return f"""##  Thank You for Confirming!

**{data['guest_name']}**, we're excited to have you join us!

Your RSVP has been recorded as: **{data['status'].title()}**

We look forward to seeing you at the event! 
"""
            elif status == "declined":
                return f"""##  Sorry You Can't Make It

**{data['guest_name']}**, thank you for letting us know.

Your RSVP has been recorded as: **{data['status'].title()}**

We'll miss you!
"""
            else:
                return f"""##  Tentative Response Recorded

**{data['guest_name']}**, thank you for your response.

Your RSVP has been recorded as: **{data['status'].title()}**

Please update your status when you have confirmed your availability.
"""
        else:
            return f" Error: {response.json().get('detail', 'Unknown error')}"

    except Exception as e:
        return f" Error: {str(e)}"


# Create Gradio Interface
with gr.Blocks(css=custom_css, title="EventFlow RSVP", theme=gr.themes.Soft()) as demo:

    # Hidden state to store RSVP token
    rsvp_token_state = gr.State(value="")

    gr.Markdown("#  EventFlow RSVP")

    # Step 1: Enter RSVP Token
    with gr.Column(visible=True) as token_entry_section:
        gr.Markdown("### Enter Your RSVP Code")
        gr.Markdown("Please enter the RSVP code from your invitation email.")

        rsvp_token_input = gr.Textbox(
            label="RSVP Code",
            placeholder="e.g., 9739437c-4527-4eb8-9b2f-f7c8f7a90318",
            info="This is the unique code from your invitation"
        )
        load_invitation_btn = gr.Button(" Load My Invitation", variant="primary", size="lg")
        token_error = gr.Markdown()

    # Step 2: RSVP Form (hidden initially)
    with gr.Column(visible=False) as rsvp_form_section:
        welcome_message = gr.Markdown()
        guest_details = gr.Markdown()

        gr.Markdown("---")
        gr.Markdown("### Please Respond to Your Invitation")

        rsvp_status = gr.Radio(
            label="Will you be attending? *",
            choices=["confirmed", "declined", "tentative"],
            value=None,
            info="Required"
        )

        rsvp_plus_ones = gr.Number(
            label="Number of Plus Ones Attending",
            value=0,
            minimum=0,
            maximum=10,
            info="How many guests will you bring?"
        )

        rsvp_dietary = gr.Textbox(
            label="Dietary Restrictions",
            placeholder="e.g., Vegetarian, No nuts, Gluten-free",
            lines=2,
            info="Let us know about any dietary requirements"
        )

        rsvp_notes = gr.Textbox(
            label="Additional Notes",
            placeholder="Any special requests or comments?",
            lines=3,
            info="Optional"
        )

        submit_rsvp_btn = gr.Button(" Submit RSVP", variant="primary", size="lg")
        rsvp_result = gr.Markdown()

    # Actions
    def on_load_invitation(token):
        """Load invitation and show form."""
        welcome, details, dietary, notes, plus_ones = load_guest_info(token)

        if "" in welcome:
            return {
                token_error: welcome,
                token_entry_section: gr.update(visible=True),
                rsvp_form_section: gr.update(visible=False),
                rsvp_token_state: ""
            }
        else:
            return {
                token_error: "",
                token_entry_section: gr.update(visible=False),
                rsvp_form_section: gr.update(visible=True),
                welcome_message: welcome,
                guest_details: details,
                rsvp_dietary: dietary,
                rsvp_notes: notes,
                rsvp_plus_ones: plus_ones,
                rsvp_token_state: token
            }

    load_invitation_btn.click(
        fn=on_load_invitation,
        inputs=rsvp_token_input,
        outputs=[
            token_error, token_entry_section, rsvp_form_section,
            welcome_message, guest_details, rsvp_dietary, rsvp_notes,
            rsvp_plus_ones, rsvp_token_state
        ]
    )

    submit_rsvp_btn.click(
        fn=submit_rsvp,
        inputs=[rsvp_token_state, rsvp_status, rsvp_plus_ones, rsvp_dietary, rsvp_notes],
        outputs=rsvp_result
    )

    # Footer
    gr.Markdown("""
    ---
    **EventFlow RSVP System** | Powered by EventFlow
    """)


if __name__ == "__main__":
    print("Starting EventFlow RSVP Page...")
    print("RSVP page will be available at: http://localhost:7861")
    print()

    demo.launch(
        server_name="0.0.0.0",
        server_port=7861,
        share=False,
        show_error=True
    )

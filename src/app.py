import streamlit as st
import json
from datetime import datetime, timedelta
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

# Page config
st.set_page_config(
    page_title="Sleep Cycle Tracker",
    page_icon="🌙",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
    .main {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    }
    .stMetric {
        background-color: rgba(255, 255, 255, 0.1);
        padding: 15px;
        border-radius: 10px;
    }
    h1, h2, h3 {
        color: white;
    }
    .stAlert {
        background-color: rgba(255, 255, 255, 0.1);
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state for data persistence
if 'sleep_entries' not in st.session_state:
    st.session_state.sleep_entries = []

if 'ai_enabled' not in st.session_state:
    # Check if AI is available
    try:
        import anthropic
        import os

        if os.getenv('ANTHROPIC_API_KEY') or st.secrets.get('ANTHROPIC_API_KEY'):
            api_key = os.getenv('ANTHROPIC_API_KEY') or st.secrets.get('ANTHROPIC_API_KEY')
            st.session_state.client = anthropic.Anthropic(api_key=api_key)
            st.session_state.ai_enabled = True
        else:
            st.session_state.ai_enabled = False
    except:
        st.session_state.ai_enabled = False


# Helper functions
def calculate_duration(bedtime: str, wake_time: str) -> float:
    """Calculate sleep duration in hours"""
    bed_hour, bed_min = map(int, bedtime.split(':'))
    wake_hour, wake_min = map(int, wake_time.split(':'))

    bed_minutes = bed_hour * 60 + bed_min
    wake_minutes = wake_hour * 60 + wake_min

    if wake_minutes < bed_minutes:
        wake_minutes += 24 * 60

    return (wake_minutes - bed_minutes) / 60


def calculate_optimal_bedtimes(wake_time: str):
    """Calculate optimal bedtimes based on 90-min sleep cycles"""
    wake_hour, wake_min = map(int, wake_time.split(':'))
    wake_minutes = wake_hour * 60 + wake_min

    optimal_times = []
    for cycles in [5, 6]:
        sleep_minutes = cycles * 90
        bed_minutes = wake_minutes - sleep_minutes

        if bed_minutes < 0:
            bed_minutes += 24 * 60

        hour = bed_minutes // 60
        minute = bed_minutes % 60

        optimal_times.append({
            "cycles": cycles,
            "bedtime": f"{hour:02d}:{minute:02d}",
            "hours": sleep_minutes / 60
        })

    return optimal_times


def get_statistics(entries, days=7):
    """Calculate sleep statistics"""
    recent = entries[:days] if len(entries) >= days else entries

    if not recent:
        return None

    avg_duration = sum(e['duration'] for e in recent) / len(recent)
    avg_quality = sum(e['quality'] for e in recent) / len(recent)

    durations = [e['duration'] for e in recent]
    mean = sum(durations) / len(durations)
    variance = sum((x - mean) ** 2 for x in durations) / len(durations)
    std_dev = variance ** 0.5

    return {
        "avg_duration": avg_duration,
        "avg_quality": avg_quality,
        "consistency": std_dev,
        "count": len(recent)
    }


def get_basic_insights(stats):
    """Get basic insights without AI"""
    if not stats:
        return "No sleep data available yet. Start logging your sleep!"

    insights = []

    # Duration analysis
    if stats['avg_duration'] < 7:
        insights.append(f"⚠️ You're averaging **{stats['avg_duration']:.1f}h/night** - below the recommended 7-9 hours")
    elif stats['avg_duration'] > 9:
        insights.append(f"💤 You're averaging **{stats['avg_duration']:.1f}h/night** - more than the typical 7-9 hours")
    else:
        insights.append(f"✅ Great! You're averaging **{stats['avg_duration']:.1f}h/night** - within the healthy range")

    # Quality analysis
    if stats['avg_quality'] < 3:
        insights.append(
            f"⚠️ Your sleep quality is low (**{stats['avg_quality']:.1f}/5**). Consider improving sleep hygiene")
    elif stats['avg_quality'] >= 4:
        insights.append(f"✅ Excellent sleep quality! (**{stats['avg_quality']:.1f}/5**)")
    else:
        insights.append(f"Sleep quality is moderate (**{stats['avg_quality']:.1f}/5**). Room for improvement")

    # Consistency analysis
    if stats['consistency'] > 1.5:
        insights.append(
            f"⚠️ Your sleep schedule varies significantly (**±{stats['consistency']:.1f}h**). Try to maintain consistent times")
    else:
        insights.append(f"✅ Good consistency in your sleep schedule (**±{stats['consistency']:.1f}h**)")

    return "\n\n".join(insights)


def get_ai_insights(entries):
    """Get AI-powered insights"""
    if not st.session_state.ai_enabled:
        return None

    stats = get_statistics(entries, 7)
    recent_data = entries[:14]

    data_summary = f"""
Recent Sleep Data (Last 14 days):
{json.dumps(recent_data, indent=2)}

7-Day Statistics:
- Average Duration: {stats['avg_duration']:.1f} hours
- Average Quality: {stats['avg_quality']:.1f}/5
- Consistency (std dev): {stats['consistency']:.2f}
- Number of Entries: {stats['count']}
"""

    try:
        message = st.session_state.client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1000,
            messages=[
                {
                    "role": "user",
                    "content": f"""You are a sleep health expert. Analyze this sleep data and provide personalized insights and recommendations.

{data_summary}

Please provide:
1. Key patterns you notice in their sleep
2. Specific, actionable recommendations to improve sleep quality
3. Any concerns or red flags
4. Positive reinforcement for good habits

Keep your response concise, supportive, and practical."""
                }
            ]
        )
        return message.content[0].text
    except Exception as e:
        return f"Error getting AI insights: {e}"


# Main UI
st.title("🌙 Sleep Cycle Tracker")
st.markdown("Track and optimize your sleep patterns for better health")

# Sidebar navigation
st.sidebar.title("Navigation")
page = st.sidebar.radio("Go to", ["Log Sleep", "History", "Analytics",
                                  "Insights" + (" 🤖" if st.session_state.ai_enabled else ""),
                                  "AI Coach 🤖" if st.session_state.ai_enabled else None])

# Remove None from pages if AI not enabled
if not st.session_state.ai_enabled and page is None:
    page = "Log Sleep"

# AI Status
if st.session_state.ai_enabled:
    st.sidebar.success("✅ AI features enabled")
else:
    st.sidebar.info("ℹ️ AI features disabled.")

# Log Sleep Page
if page == "Log Sleep":
    st.header("📝 Log Sleep Entry")

    col1, col2 = st.columns(2)

    with col1:
        bedtime = st.time_input("🌙 Bedtime", value=datetime.strptime("22:00", "%H:%M").time())

    with col2:
        wake_time = st.time_input("☀️ Wake Time", value=datetime.strptime("06:00", "%H:%M").time())

    quality = st.slider("⭐ Sleep Quality", 1, 5, 3, help="1 = Poor, 5 = Excellent")

    notes = st.text_area("📝 Notes (optional)", placeholder="How did you feel? Any dreams?")

    if st.button("💾 Log Sleep Entry", type="primary"):
        bedtime_str = bedtime.strftime("%H:%M")
        wake_time_str = wake_time.strftime("%H:%M")
        duration = calculate_duration(bedtime_str, wake_time_str)

        entry = {
            "id": datetime.now().timestamp(),
            "date": datetime.now().strftime("%Y-%m-%d"),
            "bedtime": bedtime_str,
            "wake_time": wake_time_str,
            "duration": duration,
            "quality": quality,
            "notes": notes
        }

        st.session_state.sleep_entries.insert(0, entry)
        st.success(f"✅ Sleep entry logged: {duration:.1f}h, Quality: {quality}/5")
        st.balloons()

# History Page
elif page == "History":
    st.header("📅 Sleep History")

    if not st.session_state.sleep_entries:
        st.info("No sleep entries yet. Log your first sleep session!")
    else:
        # Show last 14 entries
        for i, entry in enumerate(st.session_state.sleep_entries[:14]):
            with st.expander(f"📅 {entry['date']} - {entry['duration']:.1f}h - Quality: {entry['quality']}/5"):
                col1, col2, col3 = st.columns(3)

                with col1:
                    st.metric("🌙 Bedtime", entry['bedtime'])

                with col2:
                    st.metric("☀️ Wake Time", entry['wake_time'])

                with col3:
                    st.metric("⏰ Duration", f"{entry['duration']:.1f}h")

                if entry['notes']:
                    st.write("📝 Notes:", entry['notes'])

                if st.button(f"🗑️ Delete", key=f"delete_{i}"):
                    st.session_state.sleep_entries.pop(i)
                    st.rerun()

# Analytics Page
elif page == "Analytics":
    st.header("📊 Sleep Analytics")

    if not st.session_state.sleep_entries:
        st.info("No sleep data yet. Log some entries to see analytics!")
    else:
        stats = get_statistics(st.session_state.sleep_entries, 7)

        # Metrics
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric("📊 7-Day Average", f"{stats['avg_duration']:.1f}h")

        with col2:
            st.metric("⭐ Avg Quality", f"{stats['avg_quality']:.1f}/5")

        with col3:
            st.metric("📈 Consistency", f"±{stats['consistency']:.1f}h")

        with col4:
            st.metric("📝 Entries", stats['count'])

        st.divider()

        # Charts
        if len(st.session_state.sleep_entries) >= 2:
            df = pd.DataFrame(st.session_state.sleep_entries[:30])
            df = df.sort_values('date')

            # Duration chart
            fig_duration = go.Figure()
            fig_duration.add_trace(go.Scatter(
                x=df['date'],
                y=df['duration'],
                mode='lines+markers',
                name='Sleep Duration',
                line=dict(color='#667eea', width=3),
                marker=dict(size=8)
            ))
            fig_duration.add_hline(y=7, line_dash="dash", line_color="green", annotation_text="Min Recommended")
            fig_duration.add_hline(y=9, line_dash="dash", line_color="orange", annotation_text="Max Recommended")
            fig_duration.update_layout(
                title="Sleep Duration Trend",
                xaxis_title="Date",
                yaxis_title="Hours",
                height=400
            )
            st.plotly_chart(fig_duration, use_container_width=True)

            # Quality chart
            fig_quality = go.Figure()
            fig_quality.add_trace(go.Bar(
                x=df['date'],
                y=df['quality'],
                marker_color='#764ba2',
                name='Sleep Quality'
            ))
            fig_quality.update_layout(
                title="Sleep Quality Trend",
                xaxis_title="Date",
                yaxis_title="Quality (1-5)",
                height=400
            )
            st.plotly_chart(fig_quality, use_container_width=True)

        st.divider()

        # Optimal bedtimes
        st.subheader("💡 Optimal Bedtime Calculator")
        wake_time_input = st.time_input("🌅 Your typical wake time", value=datetime.strptime("06:30", "%H:%M").time())

        optimal = calculate_optimal_bedtimes(wake_time_input.strftime("%H:%M"))

        col1, col2 = st.columns(2)

        for i, opt in enumerate(optimal):
            with col1 if i == 0 else col2:
                st.info(f"**{opt['bedtime']}** - {opt['cycles']} cycles ({opt['hours']:.1f}h)")

# Insights Page
elif page.startswith("Insights"):
    st.header("💡 Sleep Insights")

    if not st.session_state.sleep_entries:
        st.info("No sleep data yet. Log some entries to get insights!")
    else:
        stats = get_statistics(st.session_state.sleep_entries, 7)

        # Basic insights
        st.subheader("📋 Basic Analysis")
        insights = get_basic_insights(stats)
        st.markdown(insights)

        # AI insights
        if st.session_state.ai_enabled:
            st.divider()
            st.subheader("🤖 AI-Powered Insights")

            if st.button("Generate AI Insights", type="primary"):
                with st.spinner("Analyzing your sleep patterns..."):
                    ai_insights = get_ai_insights(st.session_state.sleep_entries)
                    st.markdown(ai_insights)

        st.divider()

        # Sleep tips
        st.subheader("💤 General Sleep Tips")
        tips = [
            "Stick to a consistent sleep schedule, even on weekends",
            "Avoid screens 1 hour before bedtime",
            "Keep your bedroom cool (60-67°F / 15-19°C)",
            "Avoid caffeine after 2 PM",
            "Get regular exercise, but not close to bedtime",
            "Create a relaxing bedtime routine"
        ]
        for tip in tips:
            st.write(f"• {tip}")

# AI Coach Page
elif page == "AI Coach 🤖" and st.session_state.ai_enabled:
    st.header("🤖 AI Sleep Coach")
    st.write("Ask me anything about sleep health and get personalized advice!")

    question = st.text_area("Your question:", placeholder="e.g., Why do I wake up tired? How can I fall asleep faster?")

    if st.button("Ask Coach", type="primary"):
        if question:
            with st.spinner("Thinking..."):
                recent_data = st.session_state.sleep_entries[:7] if st.session_state.sleep_entries else []
                context = f"User's recent sleep data: {json.dumps(recent_data, indent=2)}" if recent_data else "No recent sleep data available."

                try:
                    message = st.session_state.client.messages.create(
                        model="claude-sonnet-4-20250514",
                        max_tokens=1000,
                        messages=[
                            {
                                "role": "user",
                                "content": f"""You are a knowledgeable sleep coach. Answer the user's question about sleep health.

{context}

User's question: {question}

Provide a helpful, evidence-based answer that's personalized to their sleep patterns if relevant."""
                            }
                        ]
                    )

                    st.markdown("### 💬 Coach's Response:")
                    st.markdown(message.content[0].text)
                except Exception as e:
                    st.error(f"Error: {e}")
        else:
            st.warning("Please enter a question!")

# Footer
st.sidebar.divider()
st.sidebar.caption("💡 Track your sleep consistently for better insights")
st.sidebar.caption("Data is stored in your browser session")
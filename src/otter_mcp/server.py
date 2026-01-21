"""
Otter.ai MCP Server

Provides transcript search and retrieval via Model Context Protocol (MCP).
"""

import os
import json
from datetime import datetime

from mcp.server.fastmcp import FastMCP

from .client import OtterAI, OtterAIException

# Initialize FastMCP server
mcp = FastMCP("otter-mcp")

# Global otter client (initialized on first use)
_otter_client = None


def get_otter_client() -> OtterAI:
    """Get or create authenticated Otter client"""
    global _otter_client
    if _otter_client is None:
        email = os.environ.get("OTTER_EMAIL")
        password = os.environ.get("OTTER_PASSWORD")
        if not email or not password:
            raise OtterAIException(
                "OTTER_EMAIL and OTTER_PASSWORD environment variables required. "
                "Set these in your MCP server configuration."
            )
        _otter_client = OtterAI()
        result = _otter_client.login(email, password)
        if result.get('status') != 200:
            raise OtterAIException(f"Login failed: {result}")
    return _otter_client


def format_timestamp(ts: int) -> str:
    """Convert Unix timestamp to readable date"""
    if not ts:
        return "Unknown date"
    try:
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
    except:
        return "Unknown date"


def format_duration(seconds: int) -> str:
    """Format duration in seconds to human readable"""
    if not seconds:
        return "Unknown duration"
    minutes = seconds // 60
    secs = seconds % 60
    if minutes >= 60:
        hours = minutes // 60
        minutes = minutes % 60
        return f"{hours}h {minutes}m"
    return f"{minutes}m {secs}s"


@mcp.tool()
def otter_search(query: str, limit: int = 10) -> str:
    """
    Search across all Otter.ai transcripts by keyword.

    Performs full-text search across transcript content, not just titles.
    Returns matching transcripts with speaker names and relevant snippets.

    Args:
        query: Search query - keywords, names, or phrases to find
        limit: Maximum number of results to return (default: 10)

    Returns:
        Formatted list of matching transcripts with context snippets
    """
    try:
        otter = get_otter_client()
        result = otter.search(query, size=limit)
        hits = result.get('hits', [])

        if not hits:
            return f"No transcripts found matching '{query}'"

        output = f"Found {len(hits)} transcripts matching '{query}':\n\n"

        for hit in hits:
            title = hit.get("title") or "Untitled"
            otid = hit.get("speech_otid")
            speakers = hit.get("speaker", [])
            duration = hit.get("duration", 0)
            start_time = hit.get("start_time")

            output += f"**{title}**\n"
            output += f"  ID: {otid}\n"
            output += f"  Date: {format_timestamp(start_time)}\n"
            output += f"  Duration: {format_duration(duration)}\n"
            if speakers:
                output += f"  Speakers: {', '.join(speakers)}\n"

            # Show matched snippets
            matched_transcripts = hit.get('matched_transcripts', [])[:3]
            if matched_transcripts:
                output += "  Matches:\n"
                for mt in matched_transcripts:
                    snippet = mt.get('matched_transcript', '')
                    speaker = mt.get('speaker_name', 'Unknown')
                    # Truncate long snippets
                    if len(snippet) > 150:
                        snippet = snippet[:150] + "..."
                    output += f"    [{speaker}]: \"{snippet}\"\n"

            output += "\n"

        return output

    except OtterAIException as e:
        return f"Otter API error: {str(e)}"
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
def otter_list_transcripts(limit: int = 20) -> str:
    """
    List recent Otter.ai transcripts with titles, dates, and summaries.

    Args:
        limit: Maximum number of transcripts to return (default: 20)

    Returns:
        Formatted list of recent transcripts
    """
    try:
        otter = get_otter_client()
        response = otter.get_speeches(page_size=limit)
        speeches = response.get("data", {}).get("speeches", [])[:limit]

        if not speeches:
            return "No transcripts found"

        output = f"Found {len(speeches)} transcripts:\n\n"

        for speech in speeches:
            otid = speech.get("otid")
            title = speech.get("title") or "Untitled"
            summary = speech.get("summary") or "No summary"
            created = speech.get("created_at")
            duration = speech.get("duration")

            output += f"**{title}**\n"
            output += f"  ID: {otid}\n"
            output += f"  Date: {format_timestamp(created)}\n"
            output += f"  Duration: {format_duration(duration)}\n"
            # Truncate long summaries
            if len(summary) > 200:
                summary = summary[:200] + "..."
            output += f"  Summary: {summary}\n\n"

        return output

    except OtterAIException as e:
        return f"Otter API error: {str(e)}"
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
def otter_get_transcript(transcript_id: str) -> str:
    """
    Get the full transcript text for a specific Otter recording.

    Args:
        transcript_id: The Otter transcript ID (otid) - can be found via search or list

    Returns:
        Full transcript text with speaker labels
    """
    try:
        otter = get_otter_client()
        speech = otter.get_speech(transcript_id)

        speech_data = speech.get("data", {}).get("speech", {})
        title = speech_data.get("title", "Untitled")
        transcripts = speech_data.get("transcripts", [])

        if not transcripts:
            return f"No transcript content found for '{title}'"

        full_text = [f"# {title}\n"]

        for t in transcripts:
            speaker = t.get("speaker_name", "Speaker")
            text = t.get("transcript", "")
            if text:
                full_text.append(f"**{speaker}:** {text}")

        return "\n\n".join(full_text)

    except OtterAIException as e:
        return f"Otter API error: {str(e)}"
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
def otter_get_user() -> str:
    """
    Get information about the authenticated Otter.ai user account.

    Returns:
        User account details including email and subscription info
    """
    try:
        otter = get_otter_client()
        user = otter.get_user()
        return json.dumps(user.get('data', user), indent=2)

    except OtterAIException as e:
        return f"Otter API error: {str(e)}"
    except Exception as e:
        return f"Error: {str(e)}"


def main():
    """Entry point for the MCP server"""
    mcp.run()


if __name__ == "__main__":
    main()

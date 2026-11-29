"""Actionable generation failures without exposing SDK request data or API keys."""


def generation_error_message(error):
    kind = type(error).__name__
    if kind in {"AuthenticationError", "UnauthorizedException", "UnauthorizedError"} or getattr(error, "status_code", None) == 401:
        return "An API key was rejected. Check the OpenAI and Pinecone keys in API settings or the deployment's Secrets."
    if kind == "RateLimitError":
        return "OpenAI could not accept the request. Check API quota and billing, or retry after the rate limit clears."
    if kind == "NotFoundError":
        return "The selected OpenAI model was not found or is unavailable to your account. Check the model in API settings."
    if kind in {"APIConnectionError", "APITimeoutError", "ConnectTimeout", "ReadTimeout", "ConnectionError"}:
        return "An API connection timed out or failed. Check the service connection and try again."
    message = str(error)
    if isinstance(error, FileNotFoundError) and "fonts" in message.lower():
        return "The deployment is missing poster fonts. Install the system packages listed in packages.txt and restart the app."
    if isinstance(error, ValueError):
        if message.startswith("Missing namespace:"):
            return "A configured Pinecone namespace is missing. Check the text and image namespaces in API settings."
        if "embedding dimensions" in message.lower():
            return "The embedding model does not match the Pinecone index dimensions. Choose the model used when indexing your documents."
        if message == "No factual document text retrieved":
            return "No source text was found in Pinecone. Check the index, text namespace, and text metadata in your source library."
        if message.startswith("Only ") and "cloud images" in message:
            return "Some cloud images could not be loaded. Open Image library, reload the images, and retry generation."
        if message.startswith("Text cannot fit without truncation:"):
            return "The generated copy was too long for this layout. Try a shorter brief or a different layout."
    return f"Generation could not finish ({kind}). Check the source library and API settings, then try again."

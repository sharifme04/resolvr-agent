export interface LiveListener {
  /** A new answer begins: earlier text is no longer valid. */
  readonly onThinking: () => void;
  readonly onText: (text: string) => void;
  readonly onTool: (name: string) => void;
  /** Something was stored. The conversation should be read again. */
  readonly onChanged: () => void;
}

/** Follows a conversation until the returned function is called. The browser reconnects by itself. */
export function listenToConversation(
  conversationId: string,
  listener: LiveListener,
): () => void {
  const source = new EventSource(`/v1/conversations/${conversationId}/events`);
  const on = (kind: string, react: (value: string) => void) =>
    source.addEventListener(kind, (event: MessageEvent<string>) =>
      react(JSON.parse(event.data) as string),
    );
  on("thinking", listener.onThinking);
  on("text", listener.onText);
  on("tool", listener.onTool);
  on("changed", listener.onChanged);
  return () => source.close();
}

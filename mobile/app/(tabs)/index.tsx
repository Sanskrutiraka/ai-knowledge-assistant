import React, { useCallback, useRef, useState } from 'react';
import {
  StyleSheet,
  View,
  Text,
  TextInput,
  TouchableOpacity,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
} from 'react-native';
import { useFocusEffect, useRouter } from 'expo-router';
import { executeWithWakeupRetry, sendChat } from '../../services/api';
import { getAppConfigAsync } from '../../constants/Config';
import { ChatEntry, ChatMessage, WakeupState } from '../../types/api';
import { ServerWakeupBanner } from '../../components/ServerWakeupBanner';
import { SourceChips } from '../../components/SourceChips';
import { ToolCard } from '../../components/ToolCard';
import { TraceAccordion } from '../../components/TraceAccordion';

const MAX_HISTORY_MESSAGES = 8;

const SUGGESTED_PROMPTS = [
  "What is our company's annual leave policy?",
  'Create a task to review the annual leave policy tomorrow.',
  'What is the current date and time?',
];

  function renderInlineFormatted(text: string): React.ReactNode[] {
    const parts = text.split(/(\*\*[\s\S]+?\*\*|`[^`]+`|\*[^*\n]+\*)/g);
    return parts.map((part, idx) => {
      if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
        return (
          <Text key={idx} style={styles.boldText}>
            {part.slice(2, -2).replace(/\*\*/g, '')}
          </Text>
        );
      }
      if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
        return (
          <Text key={idx} style={styles.italicText}>
            {part.slice(1, -1)}
          </Text>
        );
      }
      if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
        return (
          <Text key={idx} style={styles.inlineCodeText}>
            {part.slice(1, -1)}
          </Text>
        );
      }
      return <Text key={idx}>{part.replace(/\*\*/g, '')}</Text>;
    });
  }

  function FormattedMessageText({ text }: { text: string }) {
    const lines = text.split('\n');
    return (
      <View style={styles.formattedContainer}>
        {lines.map((line, idx) => {
          const trimmed = line.trim();
          if (!trimmed) {
            return <View key={idx} style={styles.paragraphSpacer} />;
          }
          const headingMatch = trimmed.match(/^#{1,4}\s+(.+)$/);
          if (headingMatch) {
            return (
              <Text key={idx} style={styles.headingText}>
                {renderInlineFormatted(headingMatch[1])}
              </Text>
            );
          }
          const bulletMatch = trimmed.match(/^[-*]\s+(.+)$/);
          if (bulletMatch) {
            return (
              <Text key={idx} style={styles.bulletLine}>
                {'•  '}
                {renderInlineFormatted(bulletMatch[1])}
              </Text>
            );
          }
          return (
            <Text key={idx} style={styles.assistantText}>
              {renderInlineFormatted(trimmed)}
            </Text>
          );
        })}
      </View>
    );
  }

  export default function ChatScreen() {
    const router = useRouter();
    const [inputText, setInputText] = useState<string>('');
    const [messages, setMessages] = useState<ChatEntry[]>([]);
    const [loading, setLoading] = useState<boolean>(false);
    const [error, setError] = useState<string | null>(null);
    const [wakeupState, setWakeupState] = useState<WakeupState>({
      isWaking: false,
      secondsElapsed: 0,
      message: '',
    });
    const [hasConfigUrl, setHasConfigUrl] = useState<boolean>(true);

    useFocusEffect(
      useCallback(() => {
        getAppConfigAsync().then((cfg) => {
          setHasConfigUrl(!!cfg.apiBaseUrl && cfg.apiBaseUrl.trim() !== '');
        });
      }, [])
    );

    const flatListRef = useRef<FlatList>(null);

    const handleSend = async (textToSend?: string) => {
      const rawText = textToSend || inputText;
      const trimmed = rawText.trim();
      if (!trimmed || loading) {
        return;
      }

      const userMessageId = `user-${Date.now()}`;
      const userMessage: ChatEntry = {
        id: userMessageId,
        role: 'user',
        text: trimmed,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };

      const nextMessages = [...messages, userMessage];
      setMessages(nextMessages);
      setInputText('');
      setLoading(true);
      setError(null);

      // Build history from previous messages (excluding the newest one)
      const history: ChatMessage[] = nextMessages
        .slice(-MAX_HISTORY_MESSAGES - 1, -1)
        .map((m) => ({
          role: m.role,
          content: m.text,
        }));

      try {
        const response = await executeWithWakeupRetry(
          () => sendChat(trimmed, history),
          (state) => setWakeupState(state)
        );

        const assistantMessage: ChatEntry = {
          id: `assistant-${Date.now()}`,
          role: 'assistant',
          text: response.answer,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          responseMeta: {
            route: response.route,
            sources: response.sources || [],
            tool_calls: response.tool_calls || [],
            trace: response.trace || [],
          },
        };

        setMessages((prev) => [...prev, assistantMessage]);
      } catch (err: unknown) {
        const errMsg = err instanceof Error ? err.message : 'Failed to send message';
        setError(errMsg);
        // Append an error notice as an assistant reply for visibility
        const errorMessage: ChatEntry = {
          id: `error-${Date.now()}`,
          role: 'assistant',
          text: `Error: ${errMsg}`,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        };
        setMessages((prev) => [...prev, errorMessage]);
      } finally {
        setLoading(false);
      }
    };

    const renderMessageItem = ({ item }: { item: ChatEntry }) => {
      const isUser = item.role === 'user';

      if (isUser) {
        return (
          <View style={styles.userMessageRow}>
            <View style={styles.userBubble}>
              <Text style={styles.userMessageText}>{item.text}</Text>
              <Text style={styles.userTimestamp}>{item.timestamp}</Text>
            </View>
          </View>
        );
      }

      const meta = item.responseMeta;

      return (
        <View style={styles.assistantMessageRow}>
          <View style={styles.assistantCard}>
            <View style={styles.assistantHeader}>
              <Text style={styles.assistantName}>AI Knowledge Assistant</Text>
              <Text style={styles.assistantTimestamp}>{item.timestamp}</Text>
            </View>

            <FormattedMessageText text={item.text} />

            {meta && (
              <>
                {/* Source chips */}
                <SourceChips sources={meta.sources} />

                {/* Tool execution card */}
                <ToolCard
                  toolCalls={meta.tool_calls}
                  onNavigateToTasks={() => router.push('/tasks')}
                />

                {/* Expandable How I Decided trace */}
                <TraceAccordion trace={meta.trace} route={meta.route} />
              </>
            )}
          </View>
        </View>
      );
    };

    return (
      <KeyboardAvoidingView
        style={styles.container}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={Platform.OS === 'ios' ? 90 : 0}
      >
        <ServerWakeupBanner state={wakeupState} />

        {!hasConfigUrl && (
          <TouchableOpacity
            style={styles.noUrlBanner}
            onPress={() => router.push('/modal')}
            activeOpacity={0.8}
          >
            <Text style={styles.noUrlBannerText}>
              ⚙️ No API Base URL configured. Tap here to open Settings and set your server address.
            </Text>
          </TouchableOpacity>
        )}

        {messages.length === 0 ? (
          <View style={styles.emptyContainer}>
            <Text style={styles.emptyTitle}>AI Knowledge Assistant</Text>
            <Text style={styles.emptySubtitle}>
              Ask questions about your uploaded documents, schedule tasks, or query date and time.
            </Text>

            <View style={styles.scenariosBox}>
              <Text style={styles.scenariosTitle}>Try a scenario:</Text>
              {SUGGESTED_PROMPTS.map((prompt, idx) => (
                <TouchableOpacity
                  key={`scenario-${idx}`}
                  style={styles.scenarioPill}
                  onPress={() => handleSend(prompt)}
                  activeOpacity={0.7}
                >
                  <Text style={styles.scenarioPillPrefix}>S{idx + 1}</Text>
                  <Text style={styles.scenarioPillText} numberOfLines={2}>
                    {prompt}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>
          </View>
        ) : (
          <FlatList
            ref={flatListRef}
            data={messages}
            keyExtractor={(item) => item.id}
            renderItem={renderMessageItem}
            contentContainerStyle={styles.messageList}
            onContentSizeChange={() => flatListRef.current?.scrollToEnd({ animated: true })}
          />
        )}

        {loading && (
          <View style={styles.loadingIndicatorRow}>
            <ActivityIndicator size="small" color="#2563eb" />
            <Text style={styles.loadingIndicatorText}>Thinking & executing...</Text>
          </View>
        )}

        {/* Input bar */}
        <View style={styles.inputContainer}>
          <TextInput
            style={styles.textInput}
            placeholder="Ask a question or request a task..."
            placeholderTextColor="#94a3b8"
            value={inputText}
            onChangeText={setInputText}
            multiline
            maxLength={1000}
            editable={!loading}
          />
          <TouchableOpacity
            style={[
              styles.sendButton,
              (!inputText.trim() || loading) && styles.sendButtonDisabled,
            ]}
            onPress={() => handleSend()}
            disabled={!inputText.trim() || loading}
            activeOpacity={0.8}
          >
            <Text style={styles.sendButtonText}>Send</Text>
          </TouchableOpacity>
        </View>
      </KeyboardAvoidingView>
    );
  }

  const styles = StyleSheet.create({
    container: {
      flex: 1,
      backgroundColor: '#f8fafc',
    },
    noUrlBanner: {
      backgroundColor: '#fef3c7',
      borderBottomWidth: 1,
      borderBottomColor: '#fde68a',
      paddingHorizontal: 16,
      paddingVertical: 10,
    },
    noUrlBannerText: {
      color: '#92400e',
      fontSize: 12,
      fontWeight: '600',
      lineHeight: 16,
    },
    emptyContainer: {
      flex: 1,
      alignItems: 'center',
      justifyContent: 'center',
      padding: 20,
    },
    emptyTitle: {
      fontSize: 20,
      fontWeight: '700',
      color: '#0f172a',
      marginBottom: 8,
      textAlign: 'center',
    },
    emptySubtitle: {
      fontSize: 14,
      color: '#64748b',
      textAlign: 'center',
      lineHeight: 20,
      marginBottom: 24,
      maxWidth: 320,
    },
    scenariosBox: {
      width: '100%',
      maxWidth: 360,
      gap: 8,
    },
    scenariosTitle: {
      fontSize: 12,
      fontWeight: '700',
      color: '#475569',
      textTransform: 'uppercase',
      letterSpacing: 0.5,
      marginBottom: 4,
    },
    scenarioPill: {
      flexDirection: 'row',
      alignItems: 'center',
      backgroundColor: '#ffffff',
      borderWidth: 1,
      borderColor: '#cbd5e1',
      borderRadius: 8,
      padding: 12,
      gap: 10,
      shadowColor: '#000',
      shadowOffset: { width: 0, height: 1 },
      shadowOpacity: 0.04,
      shadowRadius: 2,
      elevation: 1,
    },
    scenarioPillPrefix: {
      backgroundColor: '#eff6ff',
      color: '#2563eb',
      fontSize: 11,
      fontWeight: '800',
      paddingHorizontal: 6,
      paddingVertical: 2,
      borderRadius: 4,
    },
    scenarioPillText: {
      flex: 1,
      fontSize: 13,
      color: '#1e293b',
      fontWeight: '500',
    },
    messageList: {
      padding: 16,
      paddingBottom: 20,
      gap: 12,
    },
    userMessageRow: {
      alignItems: 'flex-end',
      marginBottom: 4,
    },
    userBubble: {
      backgroundColor: '#2563eb',
      borderRadius: 16,
      borderBottomRightRadius: 4,
      paddingHorizontal: 14,
      paddingVertical: 10,
      maxWidth: '82%',
    },
    userMessageText: {
      color: '#ffffff',
      fontSize: 15,
      lineHeight: 20,
    },
    userTimestamp: {
      color: '#bfdbfe',
      fontSize: 10,
      alignSelf: 'flex-end',
      marginTop: 4,
    },
    assistantMessageRow: {
      alignItems: 'flex-start',
      marginBottom: 4,
    },
    assistantCard: {
      backgroundColor: '#ffffff',
      borderRadius: 12,
      borderWidth: 1,
      borderColor: '#e2e8f0',
      padding: 14,
      maxWidth: '92%',
      shadowColor: '#000',
      shadowOffset: { width: 0, height: 1 },
      shadowOpacity: 0.05,
      shadowRadius: 2,
      elevation: 1,
    },
    assistantHeader: {
      flexDirection: 'row',
      justifyContent: 'space-between',
      alignItems: 'center',
      marginBottom: 8,
    },
    assistantName: {
      fontSize: 12,
      fontWeight: '700',
      color: '#3b82f6',
    },
    assistantTimestamp: {
      fontSize: 10,
      color: '#94a3b8',
    },
    assistantText: {
      fontSize: 14,
      color: '#0f172a',
      lineHeight: 21,
    },
    formattedContainer: {
      gap: 2,
    },
    paragraphSpacer: {
      height: 6,
    },
    headingText: {
      fontSize: 14,
      fontWeight: '700',
      color: '#0f172a',
      marginTop: 6,
      marginBottom: 2,
    },
    bulletLine: {
      fontSize: 14,
      color: '#0f172a',
      lineHeight: 21,
      paddingLeft: 4,
    },
    boldText: {
      fontWeight: 'bold',
      color: '#0f172a',
    },
    italicText: {
      fontStyle: 'italic',
      color: '#0f172a',
    },
    inlineCodeText: {
      fontFamily: Platform.OS === 'ios' ? 'Menlo' : 'monospace',
      fontSize: 13,
      backgroundColor: '#f1f5f9',
      color: '#1e293b',
    },
    loadingIndicatorRow: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 8,
      paddingVertical: 8,
    },
    loadingIndicatorText: {
      fontSize: 12,
      color: '#64748b',
    },
    inputContainer: {
      flexDirection: 'row',
      alignItems: 'flex-end',
      backgroundColor: '#ffffff',
      borderTopWidth: 1,
      borderTopColor: '#e2e8f0',
      paddingHorizontal: 12,
      paddingVertical: 10,
      gap: 8,
    },
    textInput: {
      flex: 1,
      backgroundColor: '#f1f5f9',
      borderRadius: 20,
      paddingHorizontal: 16,
      paddingVertical: 10,
      fontSize: 14,
      maxHeight: 100,
      color: '#0f172a',
    },
    sendButton: {
      backgroundColor: '#2563eb',
      borderRadius: 20,
      paddingHorizontal: 18,
      paddingVertical: 10,
      justifyContent: 'center',
      alignItems: 'center',
    },
    sendButtonDisabled: {
      backgroundColor: '#93c5fd',
    },
    sendButtonText: {
      color: '#ffffff',
      fontSize: 14,
      fontWeight: '700',
    },
  });

import React, { useState } from 'react';
import { StyleSheet, View, Text, TouchableOpacity } from 'react-native';
import { ToolCall } from '../types/api';

interface ToolCardProps {
  toolCalls: ToolCall[];
  onNavigateToTasks?: () => void;
}

export function ToolCard({ toolCalls, onNavigateToTasks }: ToolCardProps) {
  const [expandedIndex, setExpandedIndex] = useState<number | null>(null);

  if (!toolCalls || toolCalls.length === 0) {
    return null;
  }

  return (
    <View style={styles.container}>
      <Text style={styles.sectionHeader}>Tool Execution ({toolCalls.length}):</Text>

      {toolCalls.map((tool, idx) => {
        const isExpanded = expandedIndex === idx;
        const isSuccess = tool.status === 'success';
        const isCreateTask = tool.name === 'create_task';

        return (
          <View key={`${tool.name}-${idx}`} style={styles.card}>
            <TouchableOpacity
              style={styles.cardHeader}
              onPress={() => setExpandedIndex(isExpanded ? null : idx)}
              activeOpacity={0.7}
            >
              <View style={styles.titleRow}>
                <Text style={styles.toolIcon}>🔧</Text>
                <Text style={styles.toolName}>{tool.name}</Text>
              </View>

              <View style={styles.headerRight}>
                <View
                  style={[
                    styles.statusBadge,
                    isSuccess ? styles.statusSuccess : styles.statusError,
                  ]}
                >
                  <Text
                    style={[
                      styles.statusText,
                      isSuccess ? styles.statusTextSuccess : styles.statusTextError,
                    ]}
                  >
                    {tool.status}
                  </Text>
                </View>
                <Text style={styles.chevron}>{isExpanded ? '▲' : '▼'}</Text>
              </View>
            </TouchableOpacity>

            {isCreateTask && isSuccess && onNavigateToTasks && (
              <TouchableOpacity
                style={styles.tasksNavButton}
                onPress={onNavigateToTasks}
                activeOpacity={0.7}
              >
                <Text style={styles.tasksNavButtonText}>View Tasks in Tasks Tab →</Text>
              </TouchableOpacity>
            )}

            {isExpanded && (
              <View style={styles.detailsContainer}>
                <Text style={styles.detailLabel}>Arguments:</Text>
                <View style={styles.codeBlock}>
                  <Text style={styles.codeText}>
                    {JSON.stringify(tool.arguments, null, 2)}
                  </Text>
                </View>

                <Text style={styles.detailLabel}>Result:</Text>
                <View style={styles.codeBlock}>
                  <Text style={styles.codeText}>
                    {JSON.stringify(tool.result, null, 2)}
                  </Text>
                </View>
              </View>
            )}
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    marginTop: 10,
    gap: 8,
  },
  sectionHeader: {
    fontSize: 12,
    fontWeight: '700',
    color: '#64748b',
    marginBottom: 4,
  },
  card: {
    backgroundColor: '#f8fafc',
    borderWidth: 1,
    borderColor: '#e2e8f0',
    borderRadius: 8,
    overflow: 'hidden',
  },
  cardHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: 10,
  },
  titleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  toolIcon: {
    fontSize: 13,
  },
  toolName: {
    fontSize: 13,
    fontWeight: '700',
    color: '#0f172a',
    fontFamily: 'monospace',
  },
  headerRight: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  statusBadge: {
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 10,
  },
  statusSuccess: {
    backgroundColor: '#dcfce7',
  },
  statusError: {
    backgroundColor: '#fee2e2',
  },
  statusText: {
    fontSize: 11,
    fontWeight: '700',
  },
  statusTextSuccess: {
    color: '#15803d',
  },
  statusTextError: {
    color: '#b91c1c',
  },
  chevron: {
    fontSize: 10,
    color: '#94a3b8',
  },
  tasksNavButton: {
    backgroundColor: '#eff6ff',
    borderTopWidth: 1,
    borderTopColor: '#dbeafe',
    paddingVertical: 6,
    paddingHorizontal: 10,
  },
  tasksNavButtonText: {
    fontSize: 12,
    fontWeight: '600',
    color: '#2563eb',
  },
  detailsContainer: {
    padding: 10,
    backgroundColor: '#ffffff',
    borderTopWidth: 1,
    borderTopColor: '#e2e8f0',
  },
  detailLabel: {
    fontSize: 11,
    fontWeight: '700',
    color: '#475569',
    marginTop: 4,
    marginBottom: 4,
  },
  codeBlock: {
    backgroundColor: '#0f172a',
    padding: 8,
    borderRadius: 6,
    marginBottom: 6,
  },
  codeText: {
    color: '#e2e8f0',
    fontSize: 11,
    fontFamily: 'monospace',
  },
});

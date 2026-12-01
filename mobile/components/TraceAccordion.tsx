import React, { useState } from 'react';
import { StyleSheet, View, Text, TouchableOpacity } from 'react-native';
import { TraceStep } from '../types/api';

interface TraceAccordionProps {
  trace: TraceStep[];
  route?: 'rag' | 'tool' | 'direct';
}

export function TraceAccordion({ trace, route }: TraceAccordionProps) {
  const [expanded, setExpanded] = useState<boolean>(false);

  if (!trace || trace.length === 0) {
    return null;
  }

  return (
    <View style={styles.container}>
      <TouchableOpacity
        style={styles.toggleButton}
        onPress={() => setExpanded(!expanded)}
        activeOpacity={0.7}
      >
        <View style={styles.headerLeft}>
          <Text style={styles.toggleIcon}>🧠</Text>
          <Text style={styles.toggleText}>Agent workflow ({trace.length} step{trace.length === 1 ? '' : 's'})</Text>
          {route && (
            <View style={styles.routeBadge}>
              <Text style={styles.routeText}>{route.toUpperCase()}</Text>
            </View>
          )}
        </View>
        <Text style={styles.chevron}>{expanded ? '▲' : '▼'}</Text>
      </TouchableOpacity>

      {expanded && (
        <View style={styles.traceContent}>
          {trace.map((stepItem, index) => (
            <View key={`step-${stepItem.step || index}`} style={styles.stepItem}>
              <View style={styles.stepBadge}>
                <Text style={styles.stepBadgeText}>{stepItem.step || index + 1}</Text>
              </View>
              <Text style={styles.decisionText}>{stepItem.decision}</Text>
            </View>
          ))}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    marginTop: 10,
    borderTopWidth: 1,
    borderTopColor: '#f1f5f9',
    paddingTop: 8,
  },
  toggleButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 4,
  },
  headerLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  toggleIcon: {
    fontSize: 12,
  },
  toggleText: {
    fontSize: 12,
    fontWeight: '600',
    color: '#64748b',
  },
  routeBadge: {
    backgroundColor: '#f1f5f9',
    paddingHorizontal: 6,
    paddingVertical: 1,
    borderRadius: 4,
  },
  routeText: {
    fontSize: 10,
    fontWeight: '700',
    color: '#475569',
  },
  chevron: {
    fontSize: 10,
    color: '#94a3b8',
  },
  traceContent: {
    marginTop: 8,
    backgroundColor: '#f8fafc',
    borderRadius: 8,
    padding: 10,
    borderWidth: 1,
    borderColor: '#e2e8f0',
    gap: 8,
  },
  stepItem: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
  },
  stepBadge: {
    backgroundColor: '#3b82f6',
    width: 20,
    height: 20,
    borderRadius: 10,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 1,
  },
  stepBadgeText: {
    color: '#ffffff',
    fontSize: 11,
    fontWeight: '700',
  },
  decisionText: {
    flex: 1,
    fontSize: 12,
    color: '#1e293b',
    lineHeight: 18,
  },
});

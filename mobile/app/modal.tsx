import React, { useEffect, useState } from 'react';
import { StyleSheet, View, Text, TouchableOpacity, ActivityIndicator } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { Platform } from 'react-native';
import { getAppConfig } from '../constants/Config';
import { getHealth } from '../services/api';

export default function InfoModalScreen() {
  const config = getAppConfig();
  const [healthStatus, setHealthStatus] = useState<string>('checking...');
  const [checking, setChecking] = useState<boolean>(false);

  const checkServer = async () => {
    setChecking(true);
    setHealthStatus('checking...');
    try {
      const res = await getHealth(4000);
      setHealthStatus(res.status === 'ok' ? 'Online (OK)' : `Status: ${res.status}`);
    } catch (err: unknown) {
      setHealthStatus(err instanceof Error ? `Offline: ${err.message}` : 'Unreachable');
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    checkServer();
  }, []);

  return (
    <View style={styles.container}>
      <Text style={styles.title}>AI Knowledge Assistant</Text>
      <Text style={styles.version}>Version 1.0.0 • Mobile Client</Text>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>Configuration</Text>

        <View style={styles.row}>
          <Text style={styles.label}>API Base URL:</Text>
          <Text style={styles.value} numberOfLines={2}>
            {config.apiBaseUrl}
          </Text>
        </View>

        <View style={styles.row}>
          <Text style={styles.label}>API Key Configured:</Text>
          <Text style={styles.value}>{config.apiKey ? 'Yes (configured)' : 'No (empty)'}</Text>
        </View>

        <View style={styles.row}>
          <Text style={styles.label}>Backend Status:</Text>
          <View style={styles.statusRow}>
            {checking && <ActivityIndicator size="small" color="#2563eb" style={{ marginRight: 6 }} />}
            <Text
              style={[
                styles.value,
                healthStatus.includes('Online') ? styles.onlineText : styles.offlineText,
              ]}
            >
              {healthStatus}
            </Text>
          </View>
        </View>

        <TouchableOpacity
          style={styles.checkButton}
          onPress={checkServer}
          disabled={checking}
          activeOpacity={0.7}
        >
          <Text style={styles.checkButtonText}>Re-check /health</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>Architecture Highlights</Text>
        <Text style={styles.archText}>• RAG: Supabase pgvector + Gemini embeddings</Text>
        <Text style={styles.archText}>• Agent: 4-step loop with MCP tool calling</Text>
        <Text style={styles.archText}>• MCP Tools: create_task, get_current_datetime</Text>
        <Text style={styles.archText}>• Auto wake-up polling for Render free tier</Text>
      </View>

      <StatusBar style={Platform.OS === 'ios' ? 'light' : 'auto'} />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8fafc',
    padding: 20,
  },
  title: {
    fontSize: 20,
    fontWeight: '700',
    color: '#0f172a',
    textAlign: 'center',
    marginTop: 10,
  },
  version: {
    fontSize: 12,
    color: '#64748b',
    textAlign: 'center',
    marginTop: 4,
    marginBottom: 20,
  },
  card: {
    backgroundColor: '#ffffff',
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#e2e8f0',
    padding: 16,
    marginBottom: 16,
  },
  cardTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: '#1e293b',
    marginBottom: 12,
    borderBottomWidth: 1,
    borderBottomColor: '#f1f5f9',
    paddingBottom: 6,
  },
  row: {
    marginBottom: 10,
  },
  statusRow: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  label: {
    fontSize: 12,
    color: '#64748b',
    marginBottom: 2,
  },
  value: {
    fontSize: 13,
    fontWeight: '600',
    color: '#0f172a',
  },
  onlineText: {
    color: '#16a34a',
  },
  offlineText: {
    color: '#dc2626',
  },
  checkButton: {
    backgroundColor: '#eff6ff',
    borderWidth: 1,
    borderColor: '#bfdbfe',
    borderRadius: 6,
    paddingVertical: 8,
    alignItems: 'center',
    marginTop: 6,
  },
  checkButtonText: {
    color: '#2563eb',
    fontSize: 12,
    fontWeight: '600',
  },
  archText: {
    fontSize: 13,
    color: '#334155',
    lineHeight: 22,
  },
});

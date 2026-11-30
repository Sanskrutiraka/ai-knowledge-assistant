import React, { useEffect, useState } from 'react';
import {
  StyleSheet,
  View,
  Text,
  TextInput,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
  ScrollView,
  Platform,
} from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { getAppConfigAsync, saveAppConfig } from '../constants/Config';
import { getHealth } from '../services/api';

export default function SettingsModalScreen() {
  const [baseUrl, setBaseUrl] = useState<string>('');
  const [apiKey, setApiKey] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);
  const [saving, setSaving] = useState<boolean>(false);
  const [savedNotice, setSavedNotice] = useState<boolean>(false);
  const [testStatus, setTestStatus] = useState<string | null>(null);
  const [testing, setTesting] = useState<boolean>(false);

  useEffect(() => {
    (async () => {
      const config = await getAppConfigAsync();
      setBaseUrl(config.apiBaseUrl);
      setApiKey(config.apiKey);
      setLoading(false);
    })();
  }, []);

  const handleSave = async () => {
    setSaving(true);
    setSavedNotice(false);
    setTestStatus(null);
    try {
      await saveAppConfig({
        apiBaseUrl: baseUrl,
        apiKey,
      });
      setSavedNotice(true);
      setTimeout(() => setSavedNotice(false), 3000);
      if (Platform.OS !== 'web') {
        Alert.alert('Settings Saved', 'API settings have been updated and will be used for all requests.');
      }
    } catch {
      Alert.alert('Error', 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleTestConnection = async () => {
    setTesting(true);
    setTestStatus('Testing /health...');
    try {
      // Temporarily save before testing so client uses input URL
      await saveAppConfig({ apiBaseUrl: baseUrl, apiKey });
      const res = await getHealth(4000);
      setTestStatus(res.status === 'ok' ? 'Connected successfully! Status: ok' : `Status: ${res.status}`);
    } catch (err: unknown) {
      setTestStatus(err instanceof Error ? `Connection failed: ${err.message}` : 'Connection failed');
    } finally {
      setTesting(false);
    }
  };

  if (loading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color="#2563eb" />
      </View>
    );
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <Text style={styles.title}>API Settings</Text>
      <Text style={styles.subtitle}>
        Configure the backend connection. Settings are saved persistently on this device.
      </Text>

      <View style={styles.card}>
        <Text style={styles.label}>Backend API Base URL (Default port: 8010)</Text>
        <TextInput
          style={styles.input}
          placeholder="http://192.168.x.x:8010"
          placeholderTextColor="#94a3b8"
          value={baseUrl}
          onChangeText={setBaseUrl}
          autoCapitalize="none"
          autoCorrect={false}
        />
        <Text style={styles.hint}>
          Physical phones cannot reach http://127.0.0.1 (the phone itself). Use your computer's LAN IP with port 8010 (e.g. http://192.168.1.x:8010) or your hosted backend URL.
        </Text>

        <Text style={[styles.label, { marginTop: 14 }]}>API Key (X-API-Key)</Text>
        <TextInput
          style={styles.input}
          placeholder="Enter backend API key"
          placeholderTextColor="#94a3b8"
          value={apiKey}
          onChangeText={setApiKey}
          autoCapitalize="none"
          autoCorrect={false}
          secureTextEntry
        />

        {savedNotice && (
          <View style={styles.successBanner}>
            <Text style={styles.successText}>Settings saved persistently!</Text>
          </View>
        )}

        <TouchableOpacity
          style={[styles.saveButton, saving && styles.buttonDisabled]}
          onPress={handleSave}
          disabled={saving}
          activeOpacity={0.8}
        >
          <Text style={styles.saveButtonText}>{saving ? 'Saving...' : 'Save Settings'}</Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.testButton, testing && styles.buttonDisabled]}
          onPress={handleTestConnection}
          disabled={testing}
          activeOpacity={0.7}
        >
          {testing ? (
            <ActivityIndicator size="small" color="#2563eb" />
          ) : (
            <Text style={styles.testButtonText}>Test Connection (/health)</Text>
          )}
        </TouchableOpacity>

        {testStatus && (
          <Text
            style={[
              styles.testStatusText,
              testStatus.includes('Connected') ? styles.statusSuccess : styles.statusError,
            ]}
          >
            {testStatus}
          </Text>
        )}
      </View>

      <StatusBar style={Platform.OS === 'ios' ? 'light' : 'auto'} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8fafc',
  },
  content: {
    padding: 20,
    paddingBottom: 40,
  },
  center: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  title: {
    fontSize: 22,
    fontWeight: '700',
    color: '#0f172a',
    marginTop: 8,
  },
  subtitle: {
    fontSize: 13,
    color: '#64748b',
    marginTop: 4,
    marginBottom: 16,
    lineHeight: 18,
  },
  card: {
    backgroundColor: '#ffffff',
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#e2e8f0',
    padding: 16,
  },
  label: {
    fontSize: 13,
    fontWeight: '600',
    color: '#1e293b',
    marginBottom: 6,
  },
  input: {
    backgroundColor: '#f1f5f9',
    borderWidth: 1,
    borderColor: '#cbd5e1',
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: '#0f172a',
  },
  hint: {
    fontSize: 11,
    color: '#64748b',
    marginTop: 4,
    lineHeight: 16,
  },
  saveButton: {
    backgroundColor: '#2563eb',
    borderRadius: 8,
    paddingVertical: 12,
    alignItems: 'center',
    marginTop: 18,
  },
  saveButtonText: {
    color: '#ffffff',
    fontSize: 14,
    fontWeight: '700',
  },
  testButton: {
    backgroundColor: '#eff6ff',
    borderWidth: 1,
    borderColor: '#bfdbfe',
    borderRadius: 8,
    paddingVertical: 10,
    alignItems: 'center',
    marginTop: 10,
  },
  testButtonText: {
    color: '#2563eb',
    fontSize: 13,
    fontWeight: '600',
  },
  buttonDisabled: {
    opacity: 0.6,
  },
  successBanner: {
    backgroundColor: '#ecfdf5',
    borderWidth: 1,
    borderColor: '#a7f3d0',
    borderRadius: 6,
    padding: 8,
    marginTop: 12,
  },
  successText: {
    color: '#065f46',
    fontSize: 12,
    fontWeight: '600',
    textAlign: 'center',
  },
  testStatusText: {
    marginTop: 10,
    fontSize: 12,
    textAlign: 'center',
    fontWeight: '500',
  },
  statusSuccess: {
    color: '#16a34a',
  },
  statusError: {
    color: '#dc2626',
  },
});

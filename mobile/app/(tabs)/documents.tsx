import React, { useCallback, useState } from 'react';
import {
  StyleSheet,
  View,
  Text,
  FlatList,
  TouchableOpacity,
  RefreshControl,
  Alert,
  Platform,
  ActivityIndicator,
} from 'react-native';
import { useFocusEffect } from 'expo-router';
import * as DocumentPicker from 'expo-document-picker';
import {
  deleteDocument,
  executeWithWakeupRetry,
  listDocuments,
  uploadDocument,
} from '../../services/api';
import { DocumentInfo, WakeupState } from '../../types/api';
import { ServerWakeupBanner } from '../../components/ServerWakeupBanner';
import { StateView } from '../../components/StateView';

const MAX_FILE_SIZE = 10 * 1024 * 1024; // 10 MB

export default function DocumentsScreen() {
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [uploading, setUploading] = useState<boolean>(false);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [uploadResult, setUploadResult] = useState<DocumentInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [wakeupState, setWakeupState] = useState<WakeupState>({
    isWaking: false,
    secondsElapsed: 0,
    message: '',
  });

  const loadDocuments = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);

    try {
      const data = await executeWithWakeupRetry(
        () => listDocuments(),
        (state) => setWakeupState(state)
      );
      setDocuments(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load documents');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      loadDocuments();
    }, [loadDocuments])
  );

  const handlePickAndUpload = async () => {
    try {
      setError(null);
      setUploadResult(null);

      const pickerResult = await DocumentPicker.getDocumentAsync({
        type: ['application/pdf', 'text/plain'],
        copyToCacheDirectory: true,
      });

      if (pickerResult.canceled || !pickerResult.assets || pickerResult.assets.length === 0) {
        return;
      }

      const asset = pickerResult.assets[0];
      const filename = asset.name || 'document.pdf';
      const size = asset.size || 0;

      if (size > MAX_FILE_SIZE) {
        Alert.alert(
          'File Too Large',
          `The selected file is ${(size / (1024 * 1024)).toFixed(1)} MB. Maximum allowed size is 10 MB.`
        );
        return;
      }

      setUploading(true);
      setUploadStatus(`Uploading ${filename}...`);

      const result = await executeWithWakeupRetry(
        () =>
          uploadDocument(
            asset.uri,
            filename,
            asset.mimeType || (filename.toLowerCase().endsWith('.txt') ? 'text/plain' : 'application/pdf'),
            (asset as any).file
          ),
        (state) => setWakeupState(state)
      );

      setUploadResult(result);
      setUploadStatus(null);
      // Refresh list
      await loadDocuments(true);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Document upload failed';
      setError(message);
      Alert.alert('Upload Failed', message);
    } finally {
      setUploading(false);
      setUploadStatus(null);
    }
  };

  const confirmDelete = (doc: DocumentInfo) => {
    const performDelete = async () => {
      try {
        setLoading(true);
        setError(null);
        await executeWithWakeupRetry(
          () => deleteDocument(doc.document_id),
          (state) => setWakeupState(state)
        );
        // Refresh documents list
        await loadDocuments(true);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : 'Failed to delete document';
        setError(msg);
        Alert.alert('Delete Failed', msg);
      } finally {
        setLoading(false);
      }
    };

    if (Platform.OS === 'web') {
      if (typeof window !== 'undefined' && window.confirm(`Delete "${doc.filename}" and its chunks?`)) {
        performDelete();
      }
    } else {
      Alert.alert(
        'Delete Document',
        `Are you sure you want to delete "${doc.filename}" and all its extracted chunks?`,
        [
          { text: 'Cancel', style: 'cancel' },
          { text: 'Delete', style: 'destructive', onPress: performDelete },
        ]
      );
    }
  };

  const renderDocumentItem = ({ item }: { item: DocumentInfo }) => {
    const isPdf = item.filename.toLowerCase().endsWith('.pdf');

    return (
      <View style={styles.card}>
        <View style={styles.cardHeader}>
          <View style={[styles.typeBadge, isPdf ? styles.pdfBadge : styles.txtBadge]}>
            <Text style={styles.typeBadgeText}>{isPdf ? 'PDF' : 'TXT'}</Text>
          </View>
          <View style={styles.titleContainer}>
            <Text style={styles.filename} numberOfLines={2}>
              {item.filename}
            </Text>
            <Text style={styles.docId} numberOfLines={1}>
              ID: {item.document_id}
            </Text>
          </View>
          <TouchableOpacity
            style={styles.deleteButton}
            onPress={() => confirmDelete(item)}
            activeOpacity={0.7}
          >
            <Text style={styles.deleteButtonText}>Delete</Text>
          </TouchableOpacity>
        </View>

        <View style={styles.statsRow}>
          <View style={styles.statBox}>
            <Text style={styles.statLabel}>Pages</Text>
            <Text style={styles.statValue}>{item.pages}</Text>
          </View>
          <View style={styles.statBox}>
            <Text style={styles.statLabel}>Chunks</Text>
            <Text style={styles.statValue}>{item.chunk_count}</Text>
          </View>
        </View>
      </View>
    );
  };

  return (
    <View style={styles.container}>
      <ServerWakeupBanner state={wakeupState} />

      {/* Upload action section */}
      <View style={styles.headerSection}>
        <Text style={styles.sectionTitle}>Document Ingestion</Text>
        <Text style={styles.sectionSubtitle}>
          Upload PDF or TXT documents to extract, chunk, and index for RAG search.
        </Text>

        <TouchableOpacity
          style={[styles.uploadButton, uploading && styles.uploadButtonDisabled]}
          onPress={handlePickAndUpload}
          disabled={uploading}
          activeOpacity={0.8}
        >
          {uploading ? (
            <View style={styles.uploadingContent}>
              <ActivityIndicator color="#ffffff" size="small" />
              <Text style={styles.uploadButtonText}>{uploadStatus || 'Uploading...'}</Text>
            </View>
          ) : (
            <Text style={styles.uploadButtonText}>+ Pick & Upload Document</Text>
          )}
        </TouchableOpacity>

        {uploadResult && (
          <View style={styles.successBanner}>
            <Text style={styles.successTitle}>Document Ingested Successfully!</Text>
            <Text style={styles.successDetails}>
              {uploadResult.filename} • {uploadResult.pages} page{uploadResult.pages === 1 ? '' : 's'} •{' '}
              {uploadResult.chunk_count} chunks indexed
            </Text>
          </View>
        )}
      </View>

      {/* Documents list */}
      <View style={styles.listSection}>
        <View style={styles.listHeaderRow}>
          <Text style={styles.listTitle}>Uploaded Documents</Text>
          <Text style={styles.docCountBadge}>{documents.length}</Text>
        </View>

        <StateView
          loading={loading && !refreshing}
          loadingMessage="Loading documents..."
          error={error}
          onRetry={() => loadDocuments()}
          empty={!loading && documents.length === 0}
          emptyMessage="No documents uploaded yet"
          emptySubtext="Tap '+ Pick & Upload Document' above to ingest a PDF or TXT file."
        >
          <FlatList
            data={documents}
            keyExtractor={(item) => item.document_id}
            renderItem={renderDocumentItem}
            contentContainerStyle={styles.listContent}
            refreshControl={
              <RefreshControl refreshing={refreshing} onRefresh={() => loadDocuments(true)} />
            }
          />
        </StateView>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8fafc',
  },
  headerSection: {
    backgroundColor: '#ffffff',
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#e2e8f0',
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: '700',
    color: '#0f172a',
  },
  sectionSubtitle: {
    fontSize: 13,
    color: '#64748b',
    marginTop: 4,
    marginBottom: 12,
    lineHeight: 18,
  },
  uploadButton: {
    backgroundColor: '#2563eb',
    paddingVertical: 12,
    paddingHorizontal: 16,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  uploadButtonDisabled: {
    backgroundColor: '#93c5fd',
  },
  uploadingContent: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  uploadButtonText: {
    color: '#ffffff',
    fontSize: 15,
    fontWeight: '600',
  },
  successBanner: {
    backgroundColor: '#ecfdf5',
    borderWidth: 1,
    borderColor: '#a7f3d0',
    padding: 10,
    borderRadius: 8,
    marginTop: 12,
  },
  successTitle: {
    fontSize: 13,
    fontWeight: '700',
    color: '#065f46',
  },
  successDetails: {
    fontSize: 12,
    color: '#047857',
    marginTop: 2,
  },
  listSection: {
    flex: 1,
    paddingHorizontal: 16,
    paddingTop: 12,
  },
  listHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 10,
  },
  listTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: '#1e293b',
  },
  docCountBadge: {
    backgroundColor: '#e2e8f0',
    color: '#475569',
    fontSize: 12,
    fontWeight: '700',
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 12,
  },
  listContent: {
    paddingBottom: 24,
  },
  card: {
    backgroundColor: '#ffffff',
    borderRadius: 10,
    padding: 14,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: '#e2e8f0',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.05,
    shadowRadius: 2,
    elevation: 1,
  },
  cardHeader: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 10,
  },
  typeBadge: {
    paddingHorizontal: 6,
    paddingVertical: 3,
    borderRadius: 4,
    marginTop: 2,
  },
  pdfBadge: {
    backgroundColor: '#fee2e2',
  },
  txtBadge: {
    backgroundColor: '#e0e7ff',
  },
  typeBadgeText: {
    fontSize: 10,
    fontWeight: '700',
    color: '#1e293b',
  },
  titleContainer: {
    flex: 1,
  },
  filename: {
    fontSize: 15,
    fontWeight: '600',
    color: '#0f172a',
    lineHeight: 20,
  },
  docId: {
    fontSize: 11,
    color: '#94a3b8',
    marginTop: 2,
  },
  deleteButton: {
    backgroundColor: '#fef2f2',
    borderWidth: 1,
    borderColor: '#fecaca',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 6,
  },
  deleteButtonText: {
    color: '#dc2626',
    fontSize: 12,
    fontWeight: '600',
  },
  statsRow: {
    flexDirection: 'row',
    marginTop: 12,
    paddingTop: 10,
    borderTopWidth: 1,
    borderTopColor: '#f1f5f9',
    gap: 16,
  },
  statBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  statLabel: {
    fontSize: 12,
    color: '#64748b',
  },
  statValue: {
    fontSize: 12,
    fontWeight: '700',
    color: '#1e293b',
  },
});

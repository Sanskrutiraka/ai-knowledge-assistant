import React, { useState } from 'react';
import { StyleSheet, View, Text, TouchableOpacity } from 'react-native';
import { Source } from '../types/api';

interface SourceChipsProps {
  sources: Source[];
}

export function SourceChips({ sources }: SourceChipsProps) {
  const [selectedSource, setSelectedSource] = useState<Source | null>(null);

  if (!sources || sources.length === 0) {
    return null;
  }

  // Deduplicate by (document, page), keeping the highest-scoring snippet per page
  const dedupedMap = new Map<string, Source>();
  for (const src of sources) {
    const key = `${src.document}::${src.page}`;
    const existing = dedupedMap.get(key);
    if (!existing || src.score > existing.score) {
      dedupedMap.set(key, src);
    }
  }
  const uniqueSources = Array.from(dedupedMap.values());

  const formatSourceLabel = (src: Source): string => {
    const isPdf = src.document.toLowerCase().endsWith('.pdf');
    return isPdf ? `${src.document} · Page ${src.page + 1}` : src.document;
  };

  return (
    <View style={styles.container}>
      <Text style={styles.headerLabel}>
        {uniqueSources.length === 1 ? 'Source:' : `Sources (${uniqueSources.length}):`}
      </Text>
      <View style={styles.chipRow}>
        {uniqueSources.map((src, index) => {
          const isSelected = selectedSource === src;
          return (
            <TouchableOpacity
              key={`${src.document}-${src.page}-${index}`}
              style={[styles.chip, isSelected && styles.chipActive]}
              onPress={() => setSelectedSource(isSelected ? null : src)}
              activeOpacity={0.7}
            >
              <Text style={[styles.chipText, isSelected && styles.chipTextActive]}>
                📄 {formatSourceLabel(src)}
              </Text>
            </TouchableOpacity>
          );
        })}
      </View>

      {selectedSource && (
        <View style={styles.snippetCard}>
          <View style={styles.snippetHeader}>
            <Text style={styles.snippetDocInfo}>
              {formatSourceLabel(selectedSource)}
            </Text>
          </View>
          <Text style={styles.snippetText}>{selectedSource.snippet}</Text>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    marginTop: 10,
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: '#f1f5f9',
  },
  headerLabel: {
    fontSize: 12,
    fontWeight: '700',
    color: '#64748b',
    marginBottom: 6,
  },
  chipRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
  },
  chip: {
    backgroundColor: '#eff6ff',
    borderWidth: 1,
    borderColor: '#bfdbfe',
    borderRadius: 14,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  chipActive: {
    backgroundColor: '#2563eb',
    borderColor: '#1d4ed8',
  },
  chipText: {
    fontSize: 12,
    fontWeight: '600',
    color: '#1d4ed8',
  },
  chipTextActive: {
    color: '#ffffff',
  },
  snippetCard: {
    backgroundColor: '#f8fafc',
    borderWidth: 1,
    borderColor: '#cbd5e1',
    borderRadius: 8,
    padding: 10,
    marginTop: 8,
  },
  snippetHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 6,
    borderBottomWidth: 1,
    borderBottomColor: '#e2e8f0',
    paddingBottom: 4,
  },
  snippetDocInfo: {
    fontSize: 12,
    fontWeight: '700',
    color: '#0f172a',
  },
  snippetScore: {
    fontSize: 11,
    color: '#64748b',
    fontWeight: '600',
  },
  snippetText: {
    fontSize: 12,
    color: '#334155',
    lineHeight: 18,
    fontStyle: 'italic',
  },
});

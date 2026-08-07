import React, { useState, useRef, useEffect } from 'react';
import { synthesizeAudio } from '../../services/api';

const AudioPlayer = ({ text, language }) => {
  const [isPlaying, setIsPlaying] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const audioRef = useRef(null);
  const audioUrlRef = useRef(null);

  useEffect(() => {
    // If text or language changes, invalidate the cached audio
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
      setIsPlaying(false);
    }
  }, [text, language]);

  useEffect(() => {
    // Cleanup URL object when component unmounts
    return () => {
      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current);
      }
    };
  }, []);

  const handlePlayPause = async () => {
    setError(null);

    if (isPlaying) {
      audioRef.current.pause();
      setIsPlaying(false);
      return;
    }

    if (!audioUrlRef.current) {
      // Need to fetch audio
      setIsLoading(true);
      try {
        const audioBlob = await synthesizeAudio(text, language);
        audioUrlRef.current = URL.createObjectURL(audioBlob);
        
        audioRef.current = new Audio(audioUrlRef.current);
        
        audioRef.current.onended = () => {
          setIsPlaying(false);
        };
        
        audioRef.current.onpause = () => {
          setIsPlaying(false);
        };

        audioRef.current.onplay = () => {
          setIsPlaying(true);
        };
      } catch (err) {
        console.error("Audio generation error:", err);
        setError("Failed to generate audio.");
        setIsLoading(false);
        return;
      }
      setIsLoading(false);
    }

    if (audioRef.current) {
      audioRef.current.play().catch(err => {
        console.error("Playback error:", err);
        setError("Playback failed.");
        setIsPlaying(false);
      });
    }
  };

  return (
    <div className="audio-player" style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', marginLeft: '10px' }}>
      <button 
        onClick={handlePlayPause}
        disabled={isLoading || !text}
        className="listen-button"
        style={{
          background: 'none',
          border: '1px solid #ddd',
          borderRadius: '4px',
          padding: '4px 8px',
          cursor: (isLoading || !text) ? 'not-allowed' : 'pointer',
          display: 'flex',
          alignItems: 'center',
          gap: '4px',
          fontSize: '0.85rem'
        }}
        title="Listen to this text"
      >
        {isLoading ? (
          <span>⏳ Loading...</span>
        ) : isPlaying ? (
          <span>⏸️ Pause</span>
        ) : (
          <span>🔊 Listen</span>
        )}
      </button>
      {error && <span style={{ color: 'red', fontSize: '0.8rem' }}>{error}</span>}
    </div>
  );
};

export default AudioPlayer;

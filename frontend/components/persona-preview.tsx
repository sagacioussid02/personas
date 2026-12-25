'use client';

import React from 'react';

interface PersonaPreviewProps {
  personaData: {
    name?: string;
    bio?: string;
    communicationStyle?: string;
    skills?: string[];
    values?: string[];
    interests?: string[];
  };
  onPublish: () => Promise<void>;
  onEdit: () => void;
  isPublishing?: boolean;
}

export function PersonaPreview({
  personaData,
  onPublish,
  onEdit,
  isPublishing = false,
}: PersonaPreviewProps) {
  return (
    <div className="w-full max-w-2xl mx-auto p-6 bg-white rounded-lg shadow-md">
      <div className="mb-8">
        <h1 className="text-3xl font-bold mb-2">Review Your Persona</h1>
        <p className="text-gray-600">Please review the details below before publishing your persona.</p>
      </div>

      <div className="space-y-6 mb-8">
        {/* Name Section */}
        <div className="border-b pb-4">
          <h2 className="text-lg font-semibold text-gray-800 mb-2">Name</h2>
          <p className="text-gray-700">{personaData.name || 'Not provided'}</p>
        </div>

        {/* Bio Section */}
        <div className="border-b pb-4">
          <h2 className="text-lg font-semibold text-gray-800 mb-2">Biography</h2>
          <p className="text-gray-700 whitespace-pre-wrap">{personaData.bio || 'Not provided'}</p>
        </div>

        {/* Communication Style Section */}
        <div className="border-b pb-4">
          <h2 className="text-lg font-semibold text-gray-800 mb-2">Communication Style</h2>
          <p className="text-gray-700 whitespace-pre-wrap">{personaData.communicationStyle || 'Not provided'}</p>
        </div>

        {/* Skills Section */}
        {personaData.skills && personaData.skills.length > 0 && (
          <div className="border-b pb-4">
            <h2 className="text-lg font-semibold text-gray-800 mb-2">Skills</h2>
            <ul className="list-disc list-inside space-y-1">
              {personaData.skills.map((skill, index) => (
                <li key={`${skill}-${index}`} className="text-gray-700">
                  {skill}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Values Section */}
        {personaData.values && personaData.values.length > 0 && (
          <div className="border-b pb-4">
            <h2 className="text-lg font-semibold text-gray-800 mb-2">Values</h2>
            <ul className="list-disc list-inside space-y-1">
              {personaData.values.map((value, index) => (
                <li key={`${value}-${index}`} className="text-gray-700">
                  {value}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Interests Section */}
        {personaData.interests && personaData.interests.length > 0 && (
          <div className="pb-4">
            <h2 className="text-lg font-semibold text-gray-800 mb-2">Interests</h2>
            <ul className="list-disc list-inside space-y-1">
              {personaData.interests.map((interest, index) => (
                <li key={`${interest}-${index}`} className="text-gray-700">
                  {interest}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Action Buttons */}
      <div className="flex gap-4 justify-end">
        <button
          onClick={onEdit}
          disabled={isPublishing}
          className="px-6 py-2 border border-gray-300 rounded-lg text-gray-700 font-medium hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          Edit
        </button>
        <button
          onClick={onPublish}
          disabled={isPublishing}
          className="px-6 py-2 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          {isPublishing ? 'Publishing...' : 'Publish Persona'}
        </button>
      </div>
    </div>
  );
}

import { useEffect, useRef, useState } from "react";

import { listMaterials, listMyDocuments, uploadMaterials } from "../../services/router/document";
import { SOURCE_TYPES } from "../../api/sourceTypes";
import Button from "../common/Button";
import Field from "../common/Field";

/**
 * 추가 협업 자료 올리기 — 이미 올린 인수인계서에 PR·대화·회의록·문서를 덧붙인다.
 * 여기 올린 자료는 그 인수인계서를 배정받은 신입의 챗봇 답변 근거가 된다.
 * documentsVersion이 바뀌면(인수인계서를 새로 올림) 문서 목록을 다시 읽는다.
 */
function MaterialSection({ mentorId, documentsVersion }) {
  const inputRef = useRef(null);
  const [documents, setDocuments] = useState([]);
  const [documentId, setDocumentId] = useState("");
  const [sourceType, setSourceType] = useState("pr");
  const [files, setFiles] = useState([]);
  const [materials, setMaterials] = useState([]);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let cancelled = false;
    listMyDocuments(mentorId)
      .then(({ data }) => {
        if (cancelled) return;
        setDocuments(data || []);
        setDocumentId((current) => current || data?.[0]?.document_id || "");
      })
      .catch((err) => !cancelled && setError(err.userMessage || "문서 목록을 불러오지 못했습니다"));
    return () => {
      cancelled = true;
    };
  }, [mentorId, documentsVersion]);

  useEffect(() => {
    setMaterials([]);
    if (!documentId) return undefined;
    let cancelled = false;
    listMaterials(documentId)
      .then(({ data }) => !cancelled && setMaterials(data || []))
      .catch((err) => !cancelled && setError(err.userMessage || "자료 목록을 불러오지 못했습니다"));
    return () => {
      cancelled = true;
    };
  }, [documentId]);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const { data } = await uploadMaterials(documentId, sourceType, files);
      setMaterials(data);
      setFiles([]);
      if (inputRef.current) inputRef.current.value = "";
    } catch (err) {
      setError(err.userMessage || "업로드에 실패했습니다");
    } finally {
      setSubmitting(false);
    }
  }

  if (!documents.length) {
    return error ? <div className="banner banner-error">{error}</div> : null;
  }

  return (
    <>
      <h3 className="page-title">추가 협업 자료</h3>
      <p className="page-desc">
        PR, 대화, 회의록, 문서를 인수인계서에 덧붙이면 챗봇이 함께 근거로 답합니다. 같은 이름의 파일을
        다시 올리면 새 내용으로 바뀝니다.
      </p>

      {error && <div className="banner banner-error">{error}</div>}

      <form onSubmit={handleSubmit}>
        <Field label="어느 인수인계서에 덧붙일까요?">
          {(props) => (
            <select {...props} value={documentId} onChange={(e) => setDocumentId(e.target.value)}>
              {documents.map((document) => (
                <option key={document.document_id} value={document.document_id}>
                  {document.label}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="자료 종류">
          {(props) => (
            <select {...props} value={sourceType} onChange={(e) => setSourceType(e.target.value)}>
              {Object.entries(SOURCE_TYPES).map(([value, name]) => (
                <option key={value} value={value}>
                  {name}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="파일" hint=".txt, .md · 파일당 최대 10MB · 빈 줄로 나눈 문단 단위로 저장합니다">
          {(props) => (
            <input
              {...props}
              ref={inputRef}
              type="file"
              accept=".txt,.md"
              multiple
              onChange={(e) => setFiles(Array.from(e.target.files || []))}
            />
          )}
        </Field>
        <div className="actions actions-end">
          <Button type="submit" variant="primary" disabled={!files.length || !documentId || submitting}>
            {submitting ? "업로드 중…" : "자료 올리기"}
          </Button>
        </div>
      </form>

      {materials.length > 0 && (
        <ul className="file-picked-list">
          {materials.map((material) => (
            <li key={material.file}>
              <span className="name">{material.file}</span>
              <span className="hint">
                {SOURCE_TYPES[material.source_type]} · {material.chunks}개 조각
              </span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

export default MaterialSection;

import { useState } from 'react'
import {
  BriefcaseBusiness,
  FileText,
  Upload,
  FileUp,
  Sparkles,
  MapPin,
  CheckCircle2,
  AlertCircle,
  LoaderCircle,
  ArrowLeft,
  ClipboardPaste,
} from 'lucide-react'

// Types des réponses renvoyées par FastAPI
type Recommendation = {
  rank: number
  offer_id: string
  title: string
  city: string | null
  contract_type: string | null
  score: number
  relevance?: number | null
  context?: number | null
  common_skills: string[]
  missing_skills: string[]
  parts: Record<string, number>
}

type MatchingResponse = {
  engine_version: string
  profile_id: string
  recommendations: Recommendation[]
}

type Tab = 'profile' | 'cv' | 'text' | 'results'

const MAX_FILE_SIZE = 5 * 1024 * 1024

// Afficher les erreurs envoyées par FastAPI
async function apiError(response: Response): Promise<string> {
  const data = await response.json().catch(() => null)
  const detail = data?.detail

  if (typeof detail === 'string') {
    return detail
  }

  if (Array.isArray(detail)) {
    return detail
      .map(item => item.msg ?? 'Données invalides')
      .join(', ')
  }

  return `Erreur API (${response.status})`
}

// Affichage lisible des critères de matching
const criterionLabels: Record<string, string> = {
  skills: 'Compétences',
  skills_exact: 'Compétences exactes',
  semantic: 'Similarité sémantique',
  experience: 'Expérience',
  education: 'Diplôme',
  location: 'Localisation',
  level: 'Niveau du poste',
  contract: 'Contrat',
  nice_to_have: 'Compétences souhaitées',
}

export default function App() {
  const [activeTab, setActiveTab] = useState<Tab>('profile')

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const [results, setResults] = useState<Recommendation[]>([])
  const [engineVersion, setEngineVersion] = useState('')
  const [resultProfileId, setResultProfileId] = useState('')
  const [cvText, setCvText] = useState('')
  const [textProfileId, setTextProfileId] = useState('P-REACT-TEXT')
  // Données du profil structuré
  const [profile, setProfile] = useState({
    skills: '',
    years_experience: '2',
    education_level: 'Bac+3',
    city: 'Casablanca',
    contract_preference: '',
  })

  // État de l'import du CV
  const [cvFile, setCvFile] = useState<File | null>(null)
  const [cvProfileId, setCvProfileId] = useState('P-REACT-CV')

  // Conserver l'origine de la recherche pour le bouton retour
  const [lastSource, setLastSource] = useState<Tab>('profile')

  function changeTab(tab: Tab) {
    setError('')
    setActiveTab(tab)
  }

  // Enregistrer et afficher les recommandations
  function showResults(data: MatchingResponse, source: Tab) {
    setResults(data.recommendations)
    setEngineVersion(data.engine_version)
    setResultProfileId(data.profile_id)
    setLastSource(source)
    setError('')
    setActiveTab('results')
  }

  // Matching à partir des informations du candidat
  async function findMatches(e: React.SubmitEvent<HTMLFormElement>) {
    e.preventDefault()
    setLoading(true)
    setError('')

    try {
      const response = await fetch('/api/v1/matching/predict', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          profile: {
            profile_id: 'P-REACT-DEMO',
            skills: profile.skills
              .split(',')
              .map(skill => skill.trim())
              .filter(Boolean),
            years_experience: Number(profile.years_experience),
            education_level: profile.education_level,
            city: profile.city.trim(),
            languages: ['Français'],
            contract_preference: profile.contract_preference
              ? [profile.contract_preference]
              : [],
          },
          limit: 5,
        }),
      })

      if (!response.ok) {
        throw new Error(await apiError(response))
      }

      const data: MatchingResponse = await response.json()
      showResults(data, 'profile')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Impossible de contacter le backend FastAPI.'
      )
    } finally {
      setLoading(false)
    }
  }

  // Importer et analyser un CV PDF ou DOCX
  async function uploadCV(e: React.SubmitEvent<HTMLFormElement>) {
    e.preventDefault()

    if (!cvFile) {
      setError('Veuillez sélectionner un CV.')
      return
    }
    const extension = cvFile.name.split('.').pop()?.toLowerCase()

    if (!['pdf', 'docx'].includes(extension ?? '')) {
      setError('Format non pris en charge. Utilisez PDF ou DOCX.')
      return
    }

    if (cvFile.size > MAX_FILE_SIZE) {
      setError('Le fichier ne doit pas dépasser 5 Mo.')
      return
    }

    if (!cvProfileId.trim()) {
      setError('Veuillez renseigner un identifiant de profil.')
      return
    }

    setLoading(true)
    setError('')

    try {
      // FormData respecte le contrat multipart/form-data de FastAPI
      const formData = new FormData()
      formData.append('profile_id', cvProfileId.trim())
      formData.append('file', cvFile)
      formData.append('limit', '5')

      const response = await fetch('/api/v1/matching/predict-file', {
        method: 'POST',
        body: formData,
      })

      // Ne pas définir Content-Type manuellement avec FormData
      if (!response.ok) {
        throw new Error(await apiError(response))
      }

      const data: MatchingResponse = await response.json()
      showResults(data, 'cv')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Une erreur s'est produite pendant l'analyse du CV."
      )
    } finally {
      setLoading(false)
    }
  }

  // Analyser le texte d'un CV avec FastAPI
  async function analyzeText(e: React.SubmitEvent<HTMLFormElement>) {
    e.preventDefault()

    if (!cvText.trim()) {
      setError('Veuillez saisir le texte de votre CV.')
      return
    }

    if (cvText.length > 50000) {
      setError('Le texte ne doit pas dépasser 50 000 caractères.')
      return
    }

    setLoading(true)
    setError('')

    try {
      const response = await fetch('/api/v1/matching/predict-text', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          profile_id: textProfileId.trim(),
          text: cvText.trim(),
          limit: 5,
        }),
      })

      if (!response.ok) {
        throw new Error(await apiError(response))
      }

      const data: MatchingResponse = await response.json()
      showResults(data, 'text')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Une erreur s'est produite pendant l'analyse du texte."
      )
    } finally {
      setLoading(false)
    }
  }


  const menu = [
    { id: 'profile' as Tab, label: 'Profil candidat', icon: FileText },
    { id: 'cv' as Tab, label: 'Importer un CV', icon: Upload },
    { id: 'results' as Tab, label: 'Recommandations', icon: Sparkles },
    { id: 'text' as Tab, label: 'Coller un CV', icon: ClipboardPaste },
  ]

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* En-tête de l'application */}
      <header className="border-b border-slate-200 bg-white px-6 py-5">
        <div className="mx-auto flex max-w-6xl items-center gap-3">
          <div className="rounded-xl bg-teal-600 p-3 text-white">
            <BriefcaseBusiness size={24} />
          </div>

          <div>
            <h1 className="text-xl font-bold">E-Matching ANAPEC</h1>
            <p className="text-sm text-slate-500">
              Plateforme intelligente de matching emploi
            </p>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 py-10">
        {/* Introduction */}
        <div className="mb-8">
          <span className="text-sm font-semibold tracking-wide text-teal-700">
            MATCHING INTELLIGENT
          </span>

          <h2 className="mt-2 text-3xl font-bold">
            Trouvez les opportunités adaptées à votre profil
          </h2>

          <p className="mt-2 text-slate-500">
            Analysez vos compétences et découvrez les offres qui
            correspondent à votre parcours professionnel.
          </p>
        </div>

        <div className="grid gap-6 md:grid-cols-[240px_1fr]">
          {/* Menu latéral */}
          <nav className="self-start rounded-2xl border border-slate-200 bg-white p-3">
            {menu.map(item => {
              const Icon = item.icon

              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => changeTab(item.id)}
                  className={`mb-1 flex w-full items-center gap-3 rounded-xl px-4 py-3 text-left text-sm font-medium transition ${
                    activeTab === item.id
                      ? 'bg-teal-50 text-teal-700'
                      : 'text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  <Icon size={18} />
                  {item.label}
                </button>
              )
            })}
          </nav>

          {/* Contenu principal */}
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
            {/* PROFIL STRUCTURÉ */}
            {activeTab === 'profile' && (
              <>
                <h3 className="text-xl font-bold">
                  Votre profil professionnel
                </h3>

                <p className="mt-2 text-sm text-slate-500">
                  Renseignez vos informations pour obtenir cinq
                  recommandations personnalisées.
                </p>

                <form onSubmit={findMatches} className="mt-7 grid gap-5">
                  <label className="grid gap-2 text-sm font-medium">
                    Compétences
                    <textarea
                      required
                      rows={3}
                      placeholder="Python, SQL, analyse de données..."
                      value={profile.skills}
                      onChange={e =>
                        setProfile({
                          ...profile,
                          skills: e.target.value,
                        })
                      }
                      className="rounded-xl border border-slate-300 p-3 outline-none focus:border-teal-500"
                    />
                    <span className="text-xs font-normal text-slate-400">
                      Séparez les compétences par des virgules.
                    </span>
                  </label>

                  <div className="grid gap-5 sm:grid-cols-2">
                    <label className="grid gap-2 text-sm font-medium">
                      Années d'expérience
                      <input
                        type="number"
                        min="0"
                        required
                        value={profile.years_experience}
                        onChange={e =>
                          setProfile({
                            ...profile,
                            years_experience: e.target.value,
                          })
                        }
                        className="rounded-xl border border-slate-300 p-3"
                      />
                    </label>

                    <label className="grid gap-2 text-sm font-medium">
                      Diplôme
                      <select
                        value={profile.education_level}
                        onChange={e =>
                          setProfile({
                            ...profile,
                            education_level: e.target.value,
                          })
                        }
                        className="rounded-xl border border-slate-300 p-3"
                      >
                        {['Bac', 'Bac+2', 'Bac+3', 'Bac+5'].map(level => (
                          <option key={level} value={level}>
                            {level}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>

                  <label className="grid gap-2 text-sm font-medium">
                    Ville
                    <input
                      required
                      value={profile.city}
                      onChange={e =>
                        setProfile({
                          ...profile,
                          city: e.target.value,
                        })
                      }
                      className="rounded-xl border border-slate-300 p-3"
                    />
                  </label>

                  <label className="grid gap-2 text-sm font-medium">
                    Contrat souhaité (facultatif)
                    <select
                      value={profile.contract_preference}
                      onChange={e =>
                        setProfile({
                          ...profile,
                          contract_preference: e.target.value,
                        })
                      }
                      className="rounded-xl border border-slate-300 p-3"
                    >
                      <option value="">Aucune préférence</option>
                      <option value="CDI">CDI</option>
                      <option value="CDD">CDD</option>
                      <option value="Stage">Stage</option>
                      <option value="Intérim">Intérim</option>
                    </select>
                  </label>

                  {error && (
                    <div
                      role="alert"
                      className="flex items-start gap-2 rounded-xl bg-red-50 p-3 text-sm text-red-700"
                    >
                      <AlertCircle size={18} />
                      <span>{error}</span>
                    </div>
                  )}

                  <button
                    type="submit"
                    disabled={loading}
                    className="flex items-center justify-center gap-2 rounded-xl bg-teal-600 px-5 py-3 font-semibold text-white transition hover:bg-teal-700 disabled:opacity-50"
                  >
                    {loading ? (
                      <LoaderCircle size={18} className="animate-spin" />
                    ) : (
                      <Sparkles size={18} />
                    )}
                    {loading ? 'Analyse en cours...' : 'Trouver mes offres'}
                  </button>
                </form>
              </>
            )}

            {/* IMPORT DE CV PDF/DOCX */}
            {activeTab === 'cv' && (
              <>
                <FileUp size={38} className="mb-4 text-teal-600" />

                <h3 className="text-xl font-bold">
                  Importer votre CV
                </h3>

                <p className="mt-2 text-sm text-slate-500">
                  Importez votre CV au format PDF ou DOCX.
                  Notre moteur analysera vos compétences et
                  proposera les offres les plus adaptées.
                </p>

                <form onSubmit={uploadCV} className="mt-7 space-y-5">
                  <label className="grid gap-2 text-sm font-medium">
                    Identifiant du profil
                    <input
                      type="text"
                      required
                      value={cvProfileId}
                      onChange={e => setCvProfileId(e.target.value)}
                      className="rounded-xl border border-slate-300 p-3 outline-none focus:border-teal-500"
                    />
                  </label>

                  <label className="block rounded-2xl border-2 border-dashed border-teal-200 bg-teal-50/40 p-7 text-center">
                    <Upload
                      size={34}
                      className="mx-auto mb-3 text-teal-600"
                    />

                    <span className="block text-sm font-semibold">
                      Sélectionnez votre CV
                    </span>

                    <span className="mt-1 block text-xs text-slate-500">
                      PDF ou DOCX — maximum 5 Mo
                    </span>

                    <input
                      type="file"
                      accept=".pdf,.docx"
                      required
                      onChange={e => {
                        setCvFile(e.target.files?.[0] ?? null)
                        setError('')
                      }}
                      className="mt-4 block w-full text-sm text-slate-600
                        file:mr-4 file:rounded-lg file:border-0
                        file:bg-teal-600 file:px-4 file:py-2
                        file:font-medium file:text-white"
                    />
                  </label>

                  {cvFile && (
                    <div className="flex items-center gap-3 rounded-xl border border-teal-200 bg-teal-50 p-4">
                      <FileText size={20} className="text-teal-700" />

                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium">
                          {cvFile.name}
                        </p>

                        <p className="text-xs text-slate-500">
                          {(cvFile.size / 1024).toFixed(1)} Ko
                        </p>
                      </div>

                      <CheckCircle2
                        size={20}
                        className="ml-auto text-teal-600"
                      />
                    </div>
                  )}

                  {error && (
                    <div
                      role="alert"
                      className="flex items-start gap-2 rounded-xl bg-red-50 p-3 text-sm text-red-700"
                    >
                      <AlertCircle size={18} />
                      <span>{error}</span>
                    </div>
                  )}

                  <button
                    type="submit"
                    disabled={!cvFile || loading}
                    className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-600 px-5 py-3 font-semibold text-white transition hover:bg-teal-700 disabled:opacity-50"
                  >
                    {loading ? (
                      <LoaderCircle size={18} className="animate-spin" />
                    ) : (
                      <Sparkles size={18} />
                    )}

                    {loading
                      ? 'Analyse du CV en cours...'
                      : 'Analyser mon CV'}
                  </button>
                </form>
              </>
            )}

            {/* RÉSULTATS DU MATCHING */}
            {/* ANALYSE D'UN CV SAISI EN TEXTE */}
            {activeTab === 'text' && (
              <>
                <ClipboardPaste size={38} className="mb-4 text-teal-600" />

                <h3 className="text-xl font-bold">
                  Analyser le texte de votre CV
                </h3>

                <p className="mt-2 text-sm text-slate-500">
                  Collez votre CV pour découvrir les offres correspondant
                  à vos compétences et à votre expérience.
                </p>
                <form onSubmit={analyzeText} className="mt-7 space-y-5">
                  <label className="grid gap-2 text-sm font-medium">
                    Identifiant du profil
                    <input
                      type="text"
                      required
                      value={textProfileId}
                      onChange={e => setTextProfileId(e.target.value)}
                      className="rounded-xl border border-slate-300 p-3"
                    />
                  </label>

                  <label className="grid gap-2 text-sm font-medium">
                    Texte du CV
                    <textarea
                      required
                      rows={12}
                      maxLength={50000}
                      placeholder="Exemple : Ingénieur en informatique, 3 ans d'expérience en développement Python, SQL, FastAPI..."
                      value={cvText}
                      onChange={e => setCvText(e.target.value)}
                      className="rounded-xl border border-slate-300 p-4 outline-none focus:border-teal-500"
                    />
                    <span className="text-right text-xs font-normal text-slate-400">
                      {cvText.length.toLocaleString('fr-FR')} / 50 000 caractères
                    </span>
                  </label>

                  {error && (
                    <p role="alert" className="text-sm text-red-600">
                      {error}
                    </p>
                  )}

                  <button
                    type="submit"
                    disabled={loading || !cvText.trim() || !textProfileId.trim()}
                    className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-600 px-5 py-3 font-semibold text-white hover:bg-teal-700 disabled:opacity-50"
                  >
                    {loading ? (
                      <LoaderCircle size={18} className="animate-spin" />
                    ) : (
                      <Sparkles size={18} />
                    )}
                    {loading ? 'Analyse en cours...' : 'Analyser mon texte'}
                  </button>
                </form>
              </>
            )}
            {activeTab === 'results' && (
              <>
                <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-xl font-bold">
                      Vos recommandations
                    </h3>

                    {engineVersion && (
                      <p className="mt-1 text-xs text-slate-500">
                        Profil : {resultProfileId} · Moteur : {engineVersion}
                      </p>
                    )}
                  </div>

                  <button
                    type="button"
                    onClick={() => changeTab(lastSource)}
                    className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-50"
                  >
                    <ArrowLeft size={16} />
                    Retour
                  </button>
                </div>

                {results.length === 0 ? (
                  <p className="rounded-xl bg-slate-50 p-6 text-center text-slate-500">
                    Aucune recommandation disponible.
                    Soumettez un profil ou importez un CV.
                  </p>
                ) : (
                  <div className="space-y-5">
                    {results.map(job => (
                      <article
                        key={job.offer_id}
                        className="rounded-2xl border border-slate-200 p-5 transition hover:border-teal-300 hover:shadow-sm"
                      >
                        <div className="flex items-start justify-between gap-4">
                          <div>
                            <p className="text-xs font-semibold text-teal-700">
                              RECOMMANDATION #{job.rank}
                            </p>

                            <h4 className="mt-1 text-lg font-bold">
                              {job.title}
                            </h4>

                            <p className="mt-2 flex items-center gap-2 text-sm text-slate-500">
                              <MapPin size={15} />
                              {job.city || 'Ville non précisée'}
                              {' · '}
                              {job.contract_type || 'Contrat non précisé'}
                            </p>
                          </div>

                          <div className="shrink-0 text-right">
                            <div className="text-2xl font-bold text-teal-700">
                              {Math.round(job.score * 100)} %
                            </div>

                            <span className="text-xs text-slate-500">
                              Correspondance
                            </span>
                          </div>
                        </div>

                        {/* Barre du score */}
                        <div className="mt-4 h-2 overflow-hidden rounded-full bg-slate-100">
                          <div
                            className="h-full rounded-full bg-teal-500"
                            style={{
                              width: `${Math.max(
                                0,
                                Math.min(100, job.score * 100)
                              )}%`,
                            }}
                          />
                        </div>

                        {/* Pertinence et contexte */}
                        <div className="mt-4 grid gap-3 sm:grid-cols-2">
                          {job.relevance != null && (
                            <div className="rounded-lg bg-slate-50 p-3">
                              <p className="text-xs text-slate-500">
                                Pertinence métier
                              </p>
                              <p className="font-bold">
                                {Math.round(job.relevance * 100)} %
                              </p>
                            </div>
                          )}

                          {job.context != null && (
                            <div className="rounded-lg bg-slate-50 p-3">
                              <p className="text-xs text-slate-500">
                                Adéquation du contexte
                              </p>
                              <p className="font-bold">
                                {Math.round(job.context * 100)} %
                              </p>
                            </div>
                          )}
                        </div>

                        {/* Compétences reconnues */}
                        <div className="mt-5">
                          <h5 className="flex items-center gap-2 text-sm font-semibold">
                            <CheckCircle2
                              size={17}
                              className="text-teal-600"
                            />
                            Compétences correspondantes
                          </h5>

                          <div className="mt-2 flex flex-wrap gap-2">
                            {job.common_skills.length ? (
                              job.common_skills.map((skill, index) => (
                                <span
                                  key={`${skill}-${index}`}
                                  className="rounded-full bg-teal-50 px-3 py-1 text-xs text-teal-800"
                                >
                                  {skill}
                                </span>
                              ))
                            ) : (
                              <p className="text-xs text-slate-500">
                                Aucune compétence commune identifiée.
                              </p>
                            )}
                          </div>
                        </div>

                        {/* Compétences manquantes */}
                        {job.missing_skills.length > 0 && (
                          <div className="mt-4">
                            <h5 className="text-sm font-semibold">
                              Compétences à développer
                            </h5>

                            <div className="mt-2 flex flex-wrap gap-2">
                              {job.missing_skills.map((skill, index) => (
                                <span
                                  key={`${skill}-${index}`}
                                  className="rounded-full bg-amber-50 px-3 py-1 text-xs text-amber-800"
                                >
                                  {skill}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Détail des critères du moteur */}
                        <details className="mt-5 border-t border-slate-100 pt-4">
                          <summary className="cursor-pointer text-sm font-semibold text-teal-700">
                            Voir le détail du matching
                          </summary>

                          <div className="mt-4 grid gap-3 sm:grid-cols-2">
                            {Object.entries(job.parts).map(([key, value]) => (
                              <div key={key}>
                                <div className="mb-1 flex justify-between gap-2 text-xs">
                                  <span className="text-slate-600">
                                    {criterionLabels[key] ?? key}
                                  </span>

                                  <span className="font-semibold">
                                    {Math.round(value * 100)} %
                                  </span>
                                </div>

                                <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
                                  <div
                                    className="h-full bg-teal-500"
                                    style={{
                                      width: `${Math.max(
                                        0,
                                        Math.min(100, value * 100)
                                      )}%`,
                                    }}
                                  />
                                </div>
                              </div>
                            ))}
                          </div>
                        </details>
                      </article>
                    ))}
                  </div>
                )}

                <p className="mt-6 text-xs text-slate-400">
                  Les scores sont des indicateurs d'aide à la recommandation,
                  et non des décisions automatiques de recrutement.
                </p>
              </>
            )}
          </section>
        </div>
      </main>
    </div>
  )
}

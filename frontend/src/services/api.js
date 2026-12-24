
const API_BASE_URL =
    import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

async function request(endpoint, options = {}) {
    const { timeoutMs = 30000, ...fetchOptions } = options;

    const controller = new AbortController();

    const timeoutId = setTimeout(() => {
        controller.abort();
    }, timeoutMs);

    let response;

    try {
        response = await fetch(`${API_BASE_URL}${endpoint}`, {
            ...fetchOptions,
            signal: controller.signal,
            headers: {
                "Content-Type": "application/json",
                ...fetchOptions.headers,
            },
        });
    } catch (error) {
        if (error.name === "AbortError") {
            throw new Error(
                `Request timed out after ${Math.round(timeoutMs / 1000)} seconds. The backend may still be processing the request.`
            );
        }

        throw new Error(
            "Unable to connect to ResolveAI backend. Check that FastAPI is running."
        );
    } finally {
        clearTimeout(timeoutId);
    }

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        const detail = data?.detail;

        const message =
            typeof detail === "string"
                ? detail
                : Array.isArray(detail)
                    ? detail.map((item) => item.msg).join(", ")
                    : "Something went wrong while communicating with the server.";

        throw new Error(message);
    }

    return data;
}

export const incidentApi = {
    getIncidents(limit = 100, offset = 0) {
        return request(`/incidents?limit=${limit}&offset=${offset}`);
    },

    getIncident(id) {
        return request(`/incidents/${id}`);
    },

    createIncident(incident) {
        return request("/incidents", {
            method: "POST",
            body: JSON.stringify(incident),
        });
    },

    updateIncidentStatus(id, status) {
        return request(`/incidents/${id}/status`, {
            method: "PATCH",
            body: JSON.stringify({ status }),
        });
    },

    investigateIncident(id) {
        return request(`/incidents/${id}/investigate`, {
            method: "POST",
            timeoutMs: 180000,
        });
    },

    getInvestigationHistory(id) {
        return request(`/incidents/${id}/investigations`);
    },
};
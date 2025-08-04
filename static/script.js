// Global variables
let currentData = [];
let filteredData = [];

// DOM elements
const searchForm = document.getElementById('searchForm');
const resultsSection = document.getElementById('resultsSection');
const statsGrid = document.getElementById('statsGrid');
const resultsTableBody = document.getElementById('resultsTableBody');
const loadingSpinner = document.getElementById('loadingSpinner');
const errorMessage = document.getElementById('errorMessage');
const errorText = document.getElementById('errorText');
const searchTable = document.getElementById('searchTable');
const sortBy = document.getElementById('sortBy');
const exportBtn = document.getElementById('exportBtn');
const clearBtn = document.getElementById('clearBtn');

// Event listeners
document.addEventListener('DOMContentLoaded', function() {
    searchForm.addEventListener('submit', handleSearch);
    searchTable.addEventListener('input', handleTableSearch);
    sortBy.addEventListener('change', handleSort);
    exportBtn.addEventListener('click', exportData);
    clearBtn.addEventListener('click', clearResults);
});

// Handle search form submission
async function handleSearch(e) {
    e.preventDefault();
    
    const formData = new FormData(searchForm);
    const params = {
        lat: parseFloat(formData.get('lat')),
        lon: parseFloat(formData.get('lon')),
        r: parseFloat(formData.get('radius')) * 1000, // Convert km to meters
        currency: formData.get('currency'),
        min_m2: parseFloat(formData.get('minArea')) || 0,
        max_m2: parseFloat(formData.get('maxArea')) || 1e9,
        remove_outliers: formData.get('removeOutliers') === 'on'
    };
    
    // Add optional parameters only if they have values
    const propertyType = formData.get('propertyType');
    if (propertyType && propertyType.trim() !== '') {
        params.property_type = propertyType;
    }
    
    const maxAge = formData.get('maxAge');
    if (maxAge && maxAge.trim() !== '') {
        params.max_age = parseInt(maxAge);
    }

    showLoading();
    hideError();

    try {
        const response = await fetch('/listings?' + new URLSearchParams(params));
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        displayResults(data);
    } catch (error) {
        showError('Arama sırasında bir hata oluştu: ' + error.message);
    } finally {
        hideLoading();
    }
}

// Display results
function displayResults(data) {
    currentData = data.items || [];
    filteredData = [...currentData];
    
    displayStats(data.stats);
    displayTable();
    showResults();
}

// Display statistics
function displayStats(stats) {
    const currencySymbol = getCurrencySymbol(stats.currency);
    
    statsGrid.innerHTML = `
        <div class="stat-card">
            <h3>Toplam İlan</h3>
            <div class="value">${stats.count}</div>
            <div class="unit">adet</div>
        </div>
        <div class="stat-card">
            <h3>Ortalama m² Fiyatı</h3>
            <div class="value">${stats.mean_ppm2 ? formatNumber(stats.mean_ppm2) : 'N/A'}</div>
            <div class="unit">${currencySymbol}/m²</div>
        </div>
        <div class="stat-card">
            <h3>Medyan m² Fiyatı</h3>
            <div class="value">${stats.median_ppm2 ? formatNumber(stats.median_ppm2) : 'N/A'}</div>
            <div class="unit">${currencySymbol}/m²</div>
        </div>
        <div class="stat-card">
            <h3>Fiyat Aralığı</h3>
            <div class="value">${stats.p25 ? formatNumber(stats.p25) : 'N/A'} - ${stats.p75 ? formatNumber(stats.p75) : 'N/A'}</div>
            <div class="unit">${currencySymbol}/m²</div>
        </div>
    `;
}

// Display table
function displayTable() {
    if (filteredData.length === 0) {
        resultsTableBody.innerHTML = `
            <tr>
                <td colspan="8" style="text-align: center; padding: 2rem; color: #666;">
                    <i class="fas fa-search" style="font-size: 2rem; margin-bottom: 1rem; display: block; opacity: 0.5;"></i>
                    Sonuç bulunamadı
                </td>
            </tr>
        `;
        return;
    }

    resultsTableBody.innerHTML = filteredData.map(item => `
        <tr>
            <td>${item.id}</td>
            <td>${formatNumber(item.price)} ${getCurrencySymbol(item.currency)}</td>
            <td>${item.price_per_m2 ? formatNumber(item.price_per_m2) : 'N/A'} ${getCurrencySymbol(item.currency)}/m²</td>
            <td>${item.area_m2}</td>
            <td>${item.building_age}</td>
            <td>
                <span class="property-type-badge ${item.property_type}">
                    ${getPropertyTypeLabel(item.property_type)}
                </span>
            </td>
            <td>${formatDate(item.posted_at)}</td>
            <td>${calculateDistance(item.lat, item.lon).toFixed(1)} km</td>
        </tr>
    `).join('');
}

// Handle table search
function handleTableSearch() {
    const searchTerm = searchTable.value.toLowerCase();
    
    filteredData = currentData.filter(item => 
        item.id.toString().includes(searchTerm) ||
        item.price.toString().includes(searchTerm) ||
        (item.price_per_m2 && item.price_per_m2.toString().includes(searchTerm)) ||
        item.area_m2.toString().includes(searchTerm) ||
        item.building_age.toString().includes(searchTerm) ||
        getPropertyTypeLabel(item.property_type).toLowerCase().includes(searchTerm) ||
        formatDate(item.posted_at).toLowerCase().includes(searchTerm)
    );
    
    displayTable();
}

// Handle sorting
function handleSort() {
    const sortField = sortBy.value;
    
    filteredData.sort((a, b) => {
        let aVal = a[sortField];
        let bVal = b[sortField];
        
        // Handle null/undefined values
        if (aVal === null || aVal === undefined) aVal = 0;
        if (bVal === null || bVal === undefined) bVal = 0;
        
        // Sort in descending order for prices, ascending for others
        if (sortField.includes('price')) {
            return bVal - aVal;
        } else {
            return aVal - bVal;
        }
    });
    
    displayTable();
}

// Export data
function exportData() {
    if (filteredData.length === 0) {
        showError('Dışa aktarılacak veri bulunamadı');
        return;
    }
    
    const csvContent = generateCSV(filteredData);
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    
    if (link.download !== undefined) {
        const url = URL.createObjectURL(blob);
        link.setAttribute('href', url);
        link.setAttribute('download', `fiyat_karsilastirma_${new Date().toISOString().split('T')[0]}.csv`);
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    }
}

// Generate CSV content
function generateCSV(data) {
    const headers = ['ID', 'Fiyat', 'm² Fiyatı', 'Alan (m²)', 'Bina Yaşı', 'Emlak Türü', 'İlan Tarihi', 'Enlem', 'Boylam'];
    const rows = data.map(item => [
        item.id,
        item.price,
        item.price_per_m2 || '',
        item.area_m2,
        item.building_age,
        getPropertyTypeLabel(item.property_type),
        item.posted_at,
        item.lat,
        item.lon
    ]);
    
    return [headers, ...rows]
        .map(row => row.map(cell => `"${cell}"`).join(','))
        .join('\n');
}

// Clear results
function clearResults() {
    currentData = [];
    filteredData = [];
    hideResults();
    searchForm.reset();
}

// Utility functions
function showLoading() {
    loadingSpinner.style.display = 'flex';
    hideResults();
}

function hideLoading() {
    loadingSpinner.style.display = 'none';
}

function showResults() {
    resultsSection.style.display = 'block';
}

function hideResults() {
    resultsSection.style.display = 'none';
}

function showError(message) {
    errorText.textContent = message;
    errorMessage.style.display = 'flex';
}

function hideError() {
    errorMessage.style.display = 'none';
}

function formatNumber(num) {
    if (num === null || num === undefined) return 'N/A';
    return new Intl.NumberFormat('tr-TR').format(Math.round(num * 100) / 100);
}

function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('tr-TR');
}

function getCurrencySymbol(currency) {
    const symbols = {
        'TRY': '₺',
        'USD': '$',
        'EUR': '€'
    };
    return symbols[currency] || currency;
}

function getPropertyTypeLabel(type) {
    const labels = {
        'apartment': 'Apartman',
        'house': 'Müstakil Ev',
        'villa': 'Villa'
    };
    return labels[type] || type;
}

function calculateDistance(lat, lon) {
    // Get center coordinates from form
    const centerLat = parseFloat(document.getElementById('lat').value);
    const centerLon = parseFloat(document.getElementById('lon').value);
    
    // Haversine formula
    const R = 6371; // Earth's radius in km
    const dLat = (lat - centerLat) * Math.PI / 180;
    const dLon = (lon - centerLon) * Math.PI / 180;
    const a = Math.sin(dLat/2) * Math.sin(dLat/2) +
              Math.cos(centerLat * Math.PI / 180) * Math.cos(lat * Math.PI / 180) *
              Math.sin(dLon/2) * Math.sin(dLon/2);
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
    return R * c;
}

// Add CSS for property type badges
const style = document.createElement('style');
style.textContent = `
    .property-type-badge {
        padding: 0.25rem 0.5rem;
        border-radius: 4px;
        font-size: 0.8rem;
        font-weight: 500;
        text-transform: uppercase;
    }
    
    .property-type-badge.apartment {
        background: rgba(102, 126, 234, 0.1);
        color: #667eea;
    }
    
    .property-type-badge.house {
        background: rgba(79, 172, 254, 0.1);
        color: #4facfe;
    }
    
    .property-type-badge.villa {
        background: rgba(255, 107, 107, 0.1);
        color: #ff6b6b;
    }
`;
document.head.appendChild(style); 
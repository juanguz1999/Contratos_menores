# Script para interactuar con el API de AMSAC
# Autor: Gobierno TIC - AMSAC
# Fecha: 2026-09-25

# Configuración
$BASE_URL = "https://gatewayapp.amsac.pe"
$LOGIN_URL = "$BASE_URL/seguridad/signin"
$USERNAME = "gobierno.tic@amsac.pe"
$PASSWORD = "Amsac..2025."

# Headers comunes
$DEFAULT_HEADERS = @{
    "Origin" = "https://gatewayapp.amsac.pe"
    "Referer" = "https://gatewayapp.amsac.pe/"
}

# Variable global para el token
$script:AuthToken = $null

function Get-AuthToken {
    <#
    .SYNOPSIS
        Obtiene un token de autenticación del API de AMSAC
    .DESCRIPTION
        Realiza una petición POST al endpoint de signin con las credenciales
        configuradas y devuelve el token JWT
    .EXAMPLE
        $token = Get-AuthToken
    #>
    param(
        [string]$User = $USERNAME,
        [string]$Pass = $PASSWORD
    )

    $body = @{
        username = $User
        password = $Pass
    } | ConvertTo-Json

    try {
        $response = Invoke-WebRequest -Uri $LOGIN_URL -Method Post -ContentType "application/json" -Headers $DEFAULT_HEADERS -Body $body -UseBasicParsing
        
        if ($response.StatusCode -eq 200) {
            $data = $response.Content | ConvertFrom-Json
            if ($data.meta.result -eq "SUCCESS") {
                $script:AuthToken = $data.data.token
                Write-Host "[OK] Token obtenido exitosamente" -ForegroundColor Green
                Write-Host "[INFO] Token expira en: $((Get-Date).AddSeconds(3600))" -ForegroundColor Cyan
                return $script:AuthToken
            } else {
                Write-Host "[ERROR] $($data.meta.mensajes[0].mensaje)" -ForegroundColor Red
                return $null
            }
        }
    } catch {
        $resp = $_.Exception.Response
        if ($resp) {
            $errorBody = (New-Object System.IO.StreamReader($resp.GetResponseStream())).ReadToEnd() | ConvertFrom-Json
            Write-Host "[ERROR] Status: $([int]$resp.StatusCode)" -ForegroundColor Red
            Write-Host "[ERROR] $($errorBody.meta.mensajes[0].mensaje)" -ForegroundColor Red
        } else {
            Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
        }
        return $null
    }
}

function Invoke-AmsacApiRequest {
    <#
    .SYNOPSIS
        Realiza una petición autenticada al API de AMSAC
    .DESCRIPTION
        Usa el token JWT para hacer peticiones GET/POST/PUT/DELETE a los endpoints del API
    .PARAMETER Method
        Método HTTP (GET, POST, PUT, DELETE)
    .PARAMETER Endpoint
        Endpoint del API (ej: "/seguridad/usuarios")
    .PARAMETER Body
        Cuerpo de la petición (para POST/PUT)
    .EXAMPLE
        Invoke-AmsacApiRequest -Method GET -Endpoint "/seguridad/usuarios"
    .EXAMPLE
        Invoke-AmsacApiRequest -Method POST -Endpoint "/contratos" -Body $data
    #>
    param(
        [Parameter(Mandatory=$true)]
        [ValidateSet("GET", "POST", "PUT", "DELETE")]
        [string]$Method,
        
        [Parameter(Mandatory=$true)]
        [string]$Endpoint,
        
        [object]$Body = $null
    )

    if (-not $script:AuthToken) {
        Write-Host "[ERROR] No hay token autenticado. Ejecuta Get-AuthToken primero." -ForegroundColor Red
        return $null
    }

    $url = "$BASE_URL$Endpoint"
    $headers = $DEFAULT_HEADERS.Clone()
    $headers["Authorization"] = "Bearer $script:AuthToken"
    $headers["Content-Type"] = "application/json"

    try {
        Write-Host "[API] $Method $url" -ForegroundColor Cyan
        
        if ($Body) {
            $bodyJson = $Body | ConvertTo-Json -Depth 10
            $response = Invoke-WebRequest -Uri $url -Method $Method -Headers $headers -Body $bodyJson -UseBasicParsing
        } else {
            $response = Invoke-WebRequest -Uri $url -Method $Method -Headers $headers -UseBasicParsing
        }

        Write-Host "[OK] Status: $($response.StatusCode)" -ForegroundColor Green
        
        $responseData = $response.Content | ConvertFrom-Json
        return $responseData
    } catch {
        $resp = $_.Exception.Response
        if ($resp) {
            $errorBody = (New-Object System.IO.StreamReader($resp.GetResponseStream())).ReadToEnd()
            Write-Host "[ERROR] Status: $([int]$resp.StatusCode)" -ForegroundColor Red
            try {
                $errorJson = $errorBody | ConvertFrom-Json
                if ($errorJson.meta.mensajes) {
                    Write-Host "[ERROR] $($errorJson.meta.mensajes[0].mensaje)" -ForegroundColor Red
                } else {
                    Write-Host "[ERROR] $errorBody" -ForegroundColor Red
                }
            } catch {
                Write-Host "[ERROR] $errorBody" -ForegroundColor Red
            }
        } else {
            Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
        }
        return $null
    }
}

function Get-AmsacUserInfo {
    <#
    .SYNOPSIS
        Obtiene información del usuario autenticado
    #>
    Invoke-AmsacApiRequest -Method GET -Endpoint "/seguridad/me"
}

function Get-AmsacContratos {
    <#
    .SYNOPSIS
        Obtiene lista de contratos
    .PARAMETER Limit
        Límite de resultados (default: 50)
    .PARAMETER Offset
        Offset para paginación
    #>
    param(
        [int]$Limit = 50,
        [int]$Offset = 0
    )
    
    $endpoint = "/contratos?limit=$Limit&offset=$Offset"
    Invoke-AmsacApiRequest -Method GET -Endpoint $endpoint
}

function Get-AmsacContrato {
    <#
    .SYNOPSIS
        Obtiene detalles de un contrato específico
    .PARAMETER Id
        ID del contrato
    #>
    param(
        [Parameter(Mandatory=$true)]
        [string]$Id
    )
    
    Invoke-AmsacApiRequest -Method GET -Endpoint "/contratos/$Id"
}

function Search-AmsacContratos {
    <#
    .SYNOPSIS
        Busca contratos por criterios
    .PARAMETER Query
        Término de búsqueda
    .PARAMETER Estado
        Estado del contrato
    #>
    param(
        [string]$Query = "",
        [string]$Estado = ""
    )
    
    $params = @()
    if ($Query) { $params += "q=$Query" }
    if ($Estado) { $params += "estado=$Estado" }
    
    $queryString = if ($params.Count -gt 0) { "?" + ($params -join "&") } else { "" }
    Invoke-AmsacApiRequest -Method GET -Endpoint "/contratos/buscar$queryString"
}

function Test-AmsacConnection {
    <#
    .SYNOPSIS
        Prueba la conexión con el API de AMSAC
    #>
    Write-Host "[TEST] Probando conexión con $BASE_URL..." -ForegroundColor Yellow
    
    try {
        $response = Invoke-WebRequest -Uri "$BASE_URL/health" -Method GET -UseBasicParsing -TimeoutSec 10
        Write-Host "[OK] Conexión exitosa. Status: $($response.StatusCode)" -ForegroundColor Green
        return $true
    } catch {
        Write-Host "[ERROR] No se pudo conectar al API" -ForegroundColor Red
        Write-Host "[INFO] Verifica tu conexión a internet y que el API esté disponible" -ForegroundColor Cyan
        return $false
    }
}

# Exportar funciones
Export-ModuleMember -Function @(
    'Get-AuthToken',
    'Invoke-AmsacApiRequest', 
    'Get-AmsacUserInfo',
    'Get-AmsacContratos',
    'Get-AmsacContrato',
    'Search-AmsacContratos',
    'Test-AmsacConnection'
)

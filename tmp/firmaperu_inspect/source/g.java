/*
 * Decompiled with CFR 0.152.
 * 
 * Could not load the following classes:
 *  eu.europa.esig.dss.enumerations.DigestAlgorithm
 *  eu.europa.esig.dss.enumerations.EncryptionAlgorithm
 *  eu.europa.esig.dss.enumerations.SignaturePackaging
 *  eu.europa.esig.dss.enumerations.SignerTextHorizontalAlignment
 *  eu.europa.esig.dss.enumerations.SignerTextPosition
 *  eu.europa.esig.dss.model.DSSDocument
 *  eu.europa.esig.dss.model.FileDocument
 *  eu.europa.esig.dss.model.InMemoryDocument
 *  eu.europa.esig.dss.model.x509.CertificateToken
 *  eu.europa.esig.dss.model.x509.Token
 *  eu.europa.esig.dss.pades.DSSFileFont
 *  eu.europa.esig.dss.pades.DSSFont
 *  eu.europa.esig.dss.pades.SignatureImageParameters
 *  eu.europa.esig.dss.pades.SignatureImageTextParameters
 *  eu.europa.esig.dss.service.NonceSource
 *  eu.europa.esig.dss.service.SecureRandomNonceSource
 *  eu.europa.esig.dss.service.crl.OnlineCRLSource
 *  eu.europa.esig.dss.service.http.commons.CommonsDataLoader
 *  eu.europa.esig.dss.service.http.commons.FileCacheDataLoader
 *  eu.europa.esig.dss.service.http.commons.OCSPDataLoader
 *  eu.europa.esig.dss.service.ocsp.OnlineOCSPSource
 *  eu.europa.esig.dss.spi.DSSASN1Utils
 *  eu.europa.esig.dss.spi.client.http.DSSFileLoader
 *  eu.europa.esig.dss.spi.client.http.DataLoader
 *  eu.europa.esig.dss.spi.tsl.TLInfo
 *  eu.europa.esig.dss.spi.tsl.TrustedListsCertificateSource
 *  eu.europa.esig.dss.spi.x509.CertificateSource
 *  eu.europa.esig.dss.spi.x509.CommonCertificateSource
 *  eu.europa.esig.dss.spi.x509.ListCertificateSource
 *  eu.europa.esig.dss.spi.x509.aia.AIASource
 *  eu.europa.esig.dss.spi.x509.aia.DefaultAIASource
 *  eu.europa.esig.dss.spi.x509.revocation.RevocationSource
 *  eu.europa.esig.dss.spi.x509.revocation.RevocationToken
 *  eu.europa.esig.dss.tsl.job.TLValidationJob
 *  eu.europa.esig.dss.tsl.source.TLSource
 *  eu.europa.esig.dss.utils.Utils
 *  eu.europa.esig.dss.validation.CertificateVerifier
 *  eu.europa.esig.dss.validation.CommonCertificateVerifier
 *  eu.europa.esig.dss.validation.RevocationDataVerifier
 *  eu.europa.esig.dss.validation.SignatureValidationContext
 *  h
 *  i
 *  jakarta.ws.rs.client.Client
 *  jakarta.ws.rs.client.ClientBuilder
 *  o
 *  org.apache.commons.io.FileUtils
 *  org.apache.commons.io.FilenameUtils
 *  org.apache.pdfbox.cos.COSArray
 *  org.apache.pdfbox.cos.COSDictionary
 *  org.apache.pdfbox.cos.COSName
 *  org.apache.pdfbox.pdmodel.PDDocument
 *  org.apache.pdfbox.pdmodel.PDPage
 *  org.apache.pdfbox.pdmodel.PDPageContentStream
 *  org.apache.pdfbox.pdmodel.PDPageContentStream$AppendMode
 *  org.apache.pdfbox.pdmodel.encryption.InvalidPasswordException
 *  org.apache.pdfbox.pdmodel.font.PDFont
 *  org.apache.pdfbox.pdmodel.font.PDType1Font
 *  org.apache.pdfbox.pdmodel.interactive.digitalsignature.SignatureOptions
 *  org.apache.pdfbox.util.Matrix
 *  org.bouncycastle.asn1.ASN1Primitive
 *  org.bouncycastle.asn1.x509.AuthorityInformationAccess
 *  org.bouncycastle.asn1.x509.Extension
 *  org.bouncycastle.asn1.x509.GeneralName
 *  org.bouncycastle.asn1.x509.X509ObjectIdentifiers
 *  org.bouncycastle.cert.jcajce.JcaX509ExtensionUtils
 *  org.davidmoten.text.utils.WordWrap
 *  org.slf4j.Logger
 *  org.slf4j.LoggerFactory
 */
import eu.europa.esig.dss.enumerations.DigestAlgorithm;
import eu.europa.esig.dss.enumerations.EncryptionAlgorithm;
import eu.europa.esig.dss.enumerations.SignaturePackaging;
import eu.europa.esig.dss.enumerations.SignerTextHorizontalAlignment;
import eu.europa.esig.dss.enumerations.SignerTextPosition;
import eu.europa.esig.dss.model.DSSDocument;
import eu.europa.esig.dss.model.FileDocument;
import eu.europa.esig.dss.model.InMemoryDocument;
import eu.europa.esig.dss.model.x509.CertificateToken;
import eu.europa.esig.dss.model.x509.Token;
import eu.europa.esig.dss.pades.DSSFileFont;
import eu.europa.esig.dss.pades.DSSFont;
import eu.europa.esig.dss.pades.SignatureImageParameters;
import eu.europa.esig.dss.pades.SignatureImageTextParameters;
import eu.europa.esig.dss.service.NonceSource;
import eu.europa.esig.dss.service.SecureRandomNonceSource;
import eu.europa.esig.dss.service.crl.OnlineCRLSource;
import eu.europa.esig.dss.service.http.commons.CommonsDataLoader;
import eu.europa.esig.dss.service.http.commons.FileCacheDataLoader;
import eu.europa.esig.dss.service.http.commons.OCSPDataLoader;
import eu.europa.esig.dss.service.ocsp.OnlineOCSPSource;
import eu.europa.esig.dss.spi.DSSASN1Utils;
import eu.europa.esig.dss.spi.client.http.DSSFileLoader;
import eu.europa.esig.dss.spi.client.http.DataLoader;
import eu.europa.esig.dss.spi.tsl.TLInfo;
import eu.europa.esig.dss.spi.tsl.TrustedListsCertificateSource;
import eu.europa.esig.dss.spi.x509.CertificateSource;
import eu.europa.esig.dss.spi.x509.CommonCertificateSource;
import eu.europa.esig.dss.spi.x509.ListCertificateSource;
import eu.europa.esig.dss.spi.x509.aia.AIASource;
import eu.europa.esig.dss.spi.x509.aia.DefaultAIASource;
import eu.europa.esig.dss.spi.x509.revocation.RevocationSource;
import eu.europa.esig.dss.spi.x509.revocation.RevocationToken;
import eu.europa.esig.dss.tsl.job.TLValidationJob;
import eu.europa.esig.dss.tsl.source.TLSource;
import eu.europa.esig.dss.utils.Utils;
import eu.europa.esig.dss.validation.CertificateVerifier;
import eu.europa.esig.dss.validation.CommonCertificateVerifier;
import eu.europa.esig.dss.validation.RevocationDataVerifier;
import eu.europa.esig.dss.validation.SignatureValidationContext;
import jakarta.ws.rs.client.Client;
import jakarta.ws.rs.client.ClientBuilder;
import java.awt.Color;
import java.awt.Image;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FilenameFilter;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.SocketException;
import java.net.URL;
import java.net.URLConnection;
import java.net.UnknownHostException;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.SecureRandom;
import java.security.cert.Certificate;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.text.SimpleDateFormat;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.temporal.TemporalAccessor;
import java.util.ArrayList;
import java.util.Date;
import java.util.Enumeration;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.TimeZone;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.SSLContext;
import javax.net.ssl.X509TrustManager;
import javax.swing.ImageIcon;
import org.apache.commons.io.FileUtils;
import org.apache.commons.io.FilenameUtils;
import org.apache.pdfbox.cos.COSArray;
import org.apache.pdfbox.cos.COSDictionary;
import org.apache.pdfbox.cos.COSName;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.pdmodel.PDPage;
import org.apache.pdfbox.pdmodel.PDPageContentStream;
import org.apache.pdfbox.pdmodel.encryption.InvalidPasswordException;
import org.apache.pdfbox.pdmodel.font.PDFont;
import org.apache.pdfbox.pdmodel.font.PDType1Font;
import org.apache.pdfbox.pdmodel.interactive.digitalsignature.SignatureOptions;
import org.apache.pdfbox.util.Matrix;
import org.bouncycastle.asn1.ASN1Primitive;
import org.bouncycastle.asn1.x509.AuthorityInformationAccess;
import org.bouncycastle.asn1.x509.Extension;
import org.bouncycastle.asn1.x509.GeneralName;
import org.bouncycastle.asn1.x509.X509ObjectIdentifiers;
import org.bouncycastle.cert.jcajce.JcaX509ExtensionUtils;
import org.davidmoten.text.utils.WordWrap;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/*
 * Duplicate member names - consider using --renamedupmembers true
 */
public class g {
    private static final Logger a = LoggerFactory.getLogger(g.class);

    public static File a() {
        File file = new File(o.a);
        if (!file.exists()) {
            file.mkdirs();
        }
        return file;
    }

    public static String a(Date date) {
        SimpleDateFormat simpleDateFormat = new SimpleDateFormat("dd/MM/yyyy HH:mm:ssZ");
        simpleDateFormat.setTimeZone(TimeZone.getDefault());
        return simpleDateFormat.format(date);
    }

    public static String a(Date date, String string) {
        if (string != null) {
            try {
                Comparable<Instant> comparable = Instant.ofEpochMilli(date.getTime());
                ZoneOffset zoneOffset = ZoneOffset.of(string);
                comparable = OffsetDateTime.ofInstant(comparable, zoneOffset);
                return DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm:ssZ").format((TemporalAccessor)((Object)comparable));
            }
            catch (Exception exception) {
                a.info("offsetId incorrecto: ".concat(String.valueOf(string)));
                a.warn(exception.getMessage());
                a.info("Se usar\u00e1 la configuraci\u00f3n regional del servidor.");
                return g.a(date);
            }
        }
        return g.a(date);
    }

    /*
     * Enabled aggressive block sorting
     * Enabled unnecessary exception pruning
     * Enabled aggressive exception aggregation
     */
    public static CertificateToken[] a(CertificateToken[] certificateTokenArray, X509Certificate x509Certificate) {
        Object object = null;
        try {
            Object object2;
            String string;
            boolean bl = false;
            if (certificateTokenArray == null) {
                bl = true;
            } else {
                string = g.a(certificateTokenArray[certificateTokenArray.length - 1].getCertificate(), "CN=").toUpperCase();
                if (!string.equals(object2 = g.b(certificateTokenArray[certificateTokenArray.length - 1].getCertificate(), "CN=").toUpperCase())) {
                    bl = true;
                } else {
                    object = certificateTokenArray;
                }
            }
            if (!bl) return object;
            a.info("Obteniendo ruta de certificaci\u00f3n.");
            certificateTokenArray = g.a(x509Certificate, true);
            object = g.a(certificateTokenArray[certificateTokenArray.length - 1].getCertificate(), "CN=").toUpperCase();
            String string2 = g.b(certificateTokenArray[certificateTokenArray.length - 1].getCertificate(), "CN=").toUpperCase();
            if (!((String)object).equals(string2)) {
                object2 = new ArrayList<CertificateToken>();
                object2.add(certificateTokenArray[0]);
                boolean bl2 = false;
                do {
                    String string3;
                    if (!((String)(object = g.a((string = certificateTokenArray[0]).getCertificate(), "CN=").toUpperCase())).equals(string3 = g.b(string.getCertificate(), "CN=").toUpperCase())) {
                        certificateTokenArray = g.a(string.getCertificate(), false);
                        if (certificateTokenArray != null) {
                            object = certificateTokenArray;
                            int n = certificateTokenArray.length;
                            for (int i = 0; i < n; ++i) {
                                Object object3 = object[i];
                                object2.add(object3);
                            }
                            continue;
                        } else {
                            bl2 = true;
                            continue;
                        }
                    }
                    bl2 = true;
                } while (!bl2);
                certificateTokenArray = new CertificateToken[object2.size()];
                int n = 0;
                Iterator iterator = object2.iterator();
                while (iterator.hasNext()) {
                    CertificateToken certificateToken;
                    certificateTokenArray[n] = certificateToken = (CertificateToken)iterator.next();
                    ++n;
                }
            }
            object = certificateTokenArray;
            string = g.a(certificateTokenArray[((CertificateToken[])object).length - 1].getCertificate(), "CN=").toUpperCase();
            Object object4 = object;
            object2 = g.b(object4[((Object)object4).length - 1].getCertificate(), "CN=").toUpperCase();
            if (string.equals(object2)) return object;
            a.info("Obteniendo ruta de certificaci\u00f3n (Tipo DSS).");
            object = g.a(x509Certificate);
            string = g.a(object[((CertificateToken[])object).length - 1].getCertificate(), "CN=").toUpperCase();
            Object object5 = object;
            object2 = g.b(object5[((Object)object5).length - 1].getCertificate(), "CN=").toUpperCase();
            if (string.equals(object2)) return object;
            a.warn("No se pudo obtener la ruta de certificaci\u00f3n.");
            return new CertificateToken[]{new CertificateToken(x509Certificate)};
        }
        catch (Exception exception) {
            return new CertificateToken[]{new CertificateToken(x509Certificate)};
        }
    }

    private static CertificateToken[] a(X509Certificate x509Certificate, boolean bl) {
        CertificateToken[] certificateTokenArray;
        block10: {
            certificateTokenArray = null;
            try {
                Object object = x509Certificate.getExtensionValue(Extension.authorityInfoAccess.getId());
                if (object == null) break block10;
                object = AuthorityInformationAccess.getInstance((Object)JcaX509ExtensionUtils.parseExtensionValue((byte[])object)).getAccessDescriptions();
                CertificateFactory certificateFactory = CertificateFactory.getInstance("X.509");
                int n = ((byte[])object).length;
                for (int i = 0; i < n; ++i) {
                    Object object2 = object[i];
                    if (!object2.getAccessMethod().equals((ASN1Primitive)X509ObjectIdentifiers.id_ad_caIssuers)) continue;
                    GeneralName generalName = object2.getAccessLocation();
                    object2 = generalName;
                    if (generalName.getTagNo() != 6) continue;
                    object = new ArrayList();
                    String string = object2.getName().toString();
                    ((ArrayList)object).add(string);
                    if (string.contains("www.reniec.gob.pe/crt/sha2")) {
                        string = string.replace("www.reniec.gob.pe/crt/sha2", "crl.reniec.gob.pe/crt/sha2");
                        ((ArrayList)object).add(string);
                        string = string.replace("crl.", "crl2.");
                        ((ArrayList)object).add(string);
                    }
                    object = ((ArrayList)object).iterator();
                    while (object.hasNext()) {
                        string = (String)object.next();
                        try {
                            Iterator iterator = new URL(string).openConnection();
                            ((URLConnection)((Object)iterator)).setConnectTimeout(5000);
                            iterator = certificateFactory.generateCertificates(((URLConnection)((Object)iterator)).getInputStream());
                            if (bl) {
                                CertificateToken[] certificateTokenArray2 = new CertificateToken[iterator.size() + 1];
                                certificateTokenArray = certificateTokenArray2;
                                certificateTokenArray2[0] = new CertificateToken(x509Certificate);
                                int n2 = 1;
                                iterator = iterator.iterator();
                                while (iterator.hasNext()) {
                                    Certificate certificate = (Certificate)iterator.next();
                                    certificateTokenArray[n2] = new CertificateToken((X509Certificate)certificate);
                                    ++n2;
                                }
                                break;
                            }
                            certificateTokenArray = new CertificateToken[1];
                            Iterator iterator2 = iterator.iterator();
                            object2 = iterator2;
                            if (!iterator2.hasNext()) break;
                            iterator = (Certificate)object2.next();
                            certificateTokenArray[0] = new CertificateToken((X509Certificate)((Object)iterator));
                            break;
                        }
                        catch (Exception exception) {
                            a.info(string);
                            a.error(exception.getMessage());
                        }
                    }
                    if (certificateTokenArray == null) {
                        certificateTokenArray = new CertificateToken[]{new CertificateToken(x509Certificate)};
                    }
                    break;
                }
            }
            catch (Exception exception) {
                a.error(exception.getMessage());
                certificateTokenArray = new CertificateToken[]{new CertificateToken(x509Certificate)};
            }
        }
        return certificateTokenArray;
    }

    private static CertificateToken[] a(X509Certificate x509Certificate) {
        Object object;
        try {
            X509Certificate x509Certificate2;
            Iterator iterator;
            int n;
            object = g.a(null);
            Object object2 = new SignatureValidationContext();
            object2.addCertificateTokenForVerification(new CertificateToken(x509Certificate));
            object2.initialize((CertificateVerifier)object);
            object2.validate();
            object = new ArrayList();
            object2.getProcessedCertificates().forEach(arg_0 -> g.a((List)object, arg_0));
            object2 = new ArrayList<X509Certificate>();
            object2.add(x509Certificate);
            X509Certificate x509Certificate3 = x509Certificate;
            boolean bl = false;
            for (n = 0; n < object.size(); ++n) {
                iterator = object.iterator();
                while (iterator.hasNext()) {
                    String string;
                    x509Certificate2 = (X509Certificate)iterator.next();
                    String string2 = g.b(x509Certificate3, "CN=").toUpperCase();
                    if (!string2.equals(string = g.a(x509Certificate2, "CN=").toUpperCase())) continue;
                    object2.add(x509Certificate2);
                    x509Certificate3 = x509Certificate2;
                    string2 = g.b(x509Certificate3, "CN=").toUpperCase();
                    string = g.a(x509Certificate3, "CN=").toUpperCase();
                    if (!string2.equals(string)) break;
                    bl = true;
                    break;
                }
                if (bl) break;
            }
            n = 0;
            object = new CertificateToken[object2.size()];
            iterator = object2.iterator();
            while (iterator.hasNext()) {
                x509Certificate2 = (X509Certificate)iterator.next();
                object[n] = new CertificateToken(x509Certificate2);
                ++n;
            }
        }
        catch (Exception exception) {
            object = new CertificateToken[]{new CertificateToken(x509Certificate)};
        }
        return object;
    }

    public static TrustedListsCertificateSource a(String string, boolean bl) {
        a.info("Cargando la TSL de la ruta ".concat(String.valueOf(string)));
        TrustedListsCertificateSource trustedListsCertificateSource = g.a(string, false, bl);
        if (trustedListsCertificateSource == null) {
            a.info("Reintentando la carga de la TSL de la ruta (CleanCache) ".concat(String.valueOf(string)));
            trustedListsCertificateSource = g.a(string, true, bl);
            if (trustedListsCertificateSource == null) {
                throw new Exception("No se puede cargar la TSL");
            }
        }
        return trustedListsCertificateSource;
    }

    public static TrustedListsCertificateSource b(String string, boolean bl) {
        a.info("Cargando la TSL de la ruta (CleanCache) ".concat(String.valueOf(string)));
        string = g.a(string, true, bl);
        if (string == null) {
            a.warn("No se puede cargar la TSL");
        }
        return string;
    }

    private static TrustedListsCertificateSource a(String iterator, boolean bl, boolean bl2) {
        TrustedListsCertificateSource trustedListsCertificateSource = new TrustedListsCertificateSource();
        try {
            Object object = new CommonsDataLoader();
            object.setTimeoutConnection(5000);
            object.setTimeoutConnectionRequest(5000);
            object.setTimeoutSocket(5000);
            Object object2 = new FileCacheDataLoader();
            object2.setDataLoader((DataLoader)object);
            object2.setFileCacheDirectory(new File(o.b));
            if (bl) {
                object2.setCacheExpirationTime(0L);
            }
            TLSource tLSource = new TLSource();
            tLSource.setUrl((String)((Object)iterator));
            tLSource.setCertificateSource((CertificateSource)new CommonCertificateSource());
            iterator = Executors.newCachedThreadPool();
            object = new TLValidationJob();
            object.setOfflineDataLoader((DSSFileLoader)object2);
            object.setTrustedListSources(new TLSource[]{tLSource});
            object.setTrustedListCertificateSource(trustedListsCertificateSource);
            object.setExecutorService((ExecutorService)((Object)iterator));
            object.offlineRefresh();
            try {
                if (!iterator.isShutdown()) {
                    iterator.shutdown();
                }
            }
            catch (Exception exception) {
                object.setExecutorService(Executors.newCachedThreadPool());
            }
            if (bl2) {
                iterator = object.getSummary().getOtherTLInfos().iterator();
                while (iterator.hasNext() && (tLSource = (TLInfo)iterator.next()).getParsingCacheInfo().getTerritory() != null) {
                    if (!tLSource.getParsingCacheInfo().getTerritory().toUpperCase().equals("PE")) continue;
                    Date date = tLSource.getParsingCacheInfo().getIssueDate();
                    object = tLSource.getParsingCacheInfo().getNextUpdateDate();
                    a.info("El periodo de vigencia de la TSL es desde el " + g.a(date) + " hasta: " + g.a((Date)object));
                    object2 = new Date();
                    if (!(((Date)object2).after(date) && ((Date)object2).before((Date)object))) {
                        throw new Exception("La TSL no est\u00e1 vigente, est\u00e1 fuera de la fecha y hora del equipo (" + g.a((Date)object2) + ")");
                    }
                    if (tLSource.getValidationCacheInfo().getSigningTime() != null) {
                        if (tLSource.getValidationCacheInfo().isInvalid()) {
                            throw new Exception("La TSL no mantiene su integridad");
                        }
                    } else {
                        throw new Exception("La TSL no est\u00e1 firmada");
                    }
                    a.info("La TSL se encuentra vigente y mantiene su integridad");
                }
            }
            if (trustedListsCertificateSource.getNumberOfTrustedPublicKeys() == 0) {
                throw new Exception("No fue posible realizar el procesamiento de la TSL.");
            }
        }
        catch (Exception exception) {
            trustedListsCertificateSource = null;
            a.error(exception.getMessage());
        }
        return trustedListsCertificateSource;
    }

    public static CommonCertificateVerifier a(TrustedListsCertificateSource trustedListsCertificateSource) {
        CommonsDataLoader commonsDataLoader = new CommonsDataLoader();
        commonsDataLoader.setTimeoutConnection(5000);
        commonsDataLoader.setTimeoutConnectionRequest(5000);
        commonsDataLoader.setTimeoutSocket(5000);
        FileCacheDataLoader fileCacheDataLoader = new FileCacheDataLoader();
        fileCacheDataLoader.setDataLoader((DataLoader)commonsDataLoader);
        fileCacheDataLoader.setFileCacheDirectory(new File(o.a));
        commonsDataLoader = new OCSPDataLoader();
        commonsDataLoader.setTimeoutConnection(5000);
        commonsDataLoader.setTimeoutConnectionRequest(5000);
        commonsDataLoader.setTimeoutSocket(5000);
        OnlineOCSPSource onlineOCSPSource = new OnlineOCSPSource();
        onlineOCSPSource.setDataLoader((DataLoader)commonsDataLoader);
        onlineOCSPSource.setNonceSource((NonceSource)new SecureRandomNonceSource());
        onlineOCSPSource.setCertIDDigestAlgorithm(DigestAlgorithm.SHA256);
        commonsDataLoader = new OnlineCRLSource((DataLoader)fileCacheDataLoader);
        commonsDataLoader.setDataLoader((DataLoader)fileCacheDataLoader);
        CommonCertificateVerifier commonCertificateVerifier = new CommonCertificateVerifier();
        RevocationDataVerifier revocationDataVerifier = commonCertificateVerifier.getRevocationDataVerifier();
        if (revocationDataVerifier == null) {
            revocationDataVerifier = RevocationDataVerifier.createDefaultRevocationDataVerifier();
            commonCertificateVerifier.setRevocationDataVerifier(revocationDataVerifier);
        }
        HashMap<EncryptionAlgorithm, Integer> hashMap = new HashMap<EncryptionAlgorithm, Integer>();
        hashMap.put(EncryptionAlgorithm.RSA, 2048);
        revocationDataVerifier.setAcceptableEncryptionAlgorithmKeyLength(hashMap);
        commonCertificateVerifier.setDefaultDigestAlgorithm(DigestAlgorithm.SHA256);
        commonCertificateVerifier.setCheckRevocationForUntrustedChains(false);
        if (trustedListsCertificateSource != null) {
            commonCertificateVerifier.setTrustedCertSources(new CertificateSource[]{trustedListsCertificateSource});
        }
        commonCertificateVerifier.setOcspSource((RevocationSource)onlineOCSPSource);
        commonCertificateVerifier.setCrlSource((RevocationSource)commonsDataLoader);
        commonCertificateVerifier.setAIASource((AIASource)new DefaultAIASource((DataLoader)fileCacheDataLoader));
        return commonCertificateVerifier;
    }

    public static String a(TrustedListsCertificateSource trustedListsCertificateSource, CommonCertificateSource commonCertificateSource, CertificateToken certificateToken) {
        String string = g.b(trustedListsCertificateSource, commonCertificateSource, certificateToken);
        Object object = "Certificado ra\u00edz no est\u00e1 en TSL";
        if (string.toLowerCase().contains(((String)object).toLowerCase())) {
            object = new File(o.b);
            try {
                a.info("Limpiando TSL existente en el directorio " + ((File)object).getPath());
                FileUtils.deleteDirectory((File)object);
                Thread.sleep(500L);
            }
            catch (IOException | InterruptedException exception) {
                a.error(exception.getMessage());
            }
        }
        object = "Sin informaci\u00f3n de revocaci\u00f3n";
        if (string.toLowerCase().contains(((String)object).toLowerCase())) {
            g.a();
            string = g.b(trustedListsCertificateSource, commonCertificateSource, certificateToken);
        }
        return string;
    }

    private static String b(TrustedListsCertificateSource trustedListsCertificateSource, CommonCertificateSource commonCertificateSource, CertificateToken certificateToken) {
        CertificateToken certificateToken22;
        Object object = new TrustedListsCertificateSource();
        Iterator iterator = new HashMap<CertificateToken, List>();
        for (CertificateToken certificateToken22 : trustedListsCertificateSource.getCertificates()) {
            if (!certificateToken22.isSelfSigned()) continue;
            iterator.put(certificateToken22, trustedListsCertificateSource.getTrustServices(certificateToken22));
        }
        object.setTrustPropertiesByCertificates(iterator);
        Object object22 = g.a((TrustedListsCertificateSource)object);
        object22.setAdjunctCertSources(new CertificateSource[]{commonCertificateSource});
        certificateToken22 = new SignatureValidationContext();
        certificateToken22.addCertificateTokenForVerification(certificateToken);
        certificateToken22.initialize((CertificateVerifier)object22);
        certificateToken22.validate();
        trustedListsCertificateSource = object22;
        commonCertificateSource = certificateToken22;
        boolean bl = true;
        object = "";
        for (Object object22 : commonCertificateSource.getProcessedRevocations()) {
            a.info("DSS ID: " + object22.getDSSIdAsString() + " - " + object22.getRevocationType() + " generado por: " + g.a(object22.getIssuerCertificateToken().getCertificate(), "CN="));
        }
        for (Object object22 : commonCertificateSource.getProcessedCertificates()) {
            a.info("DSS ID: " + object22.getDSSIdAsString() + " - Certificado: " + g.a(object22.getCertificate(), "CN="));
            object = (String)object + g.a(object22.getCertificate(), "CN=") + ": ";
            if (object22.isSelfSigned()) {
                if (g.a((Token)object22, trustedListsCertificateSource.getTrustedCertSources())) {
                    if (object22.isValidOn(commonCertificateSource.getCurrentTime())) {
                        object = (String)object + "Certificado ra\u00edz en TSL v\u00e1lido, ";
                        continue;
                    }
                    object = (String)object + "Certificado ra\u00edz en TSL con vigencia no v\u00e1lido, ";
                    bl = false;
                    continue;
                }
                object = (String)object + "Certificado ra\u00edz no est\u00e1 en TSL, ";
                bl = false;
                continue;
            }
            if (g.a((Token)object22, trustedListsCertificateSource.getTrustedCertSources())) {
                if (object22.isValidOn(commonCertificateSource.getCurrentTime())) {
                    object22 = g.a((CertificateToken)object22, (SignatureValidationContext)certificateToken22, true);
                    object = (String)object + (String)object22.get("result");
                    if (((Boolean)object22.get("valid")).booleanValue()) continue;
                    bl = false;
                    continue;
                }
                object = (String)object + "Certificado intermedio en TSL con vigencia no v\u00e1lido, ";
                bl = false;
                continue;
            }
            if (!object22.isValidOn(commonCertificateSource.getCurrentTime())) {
                object = (String)object + "Vigencia no v\u00e1lido, ";
                bl = false;
                continue;
            }
            if (DSSASN1Utils.hasIdPkixOcspNoCheckExtension((CertificateToken)object22)) {
                object = (String)object + "V\u00e1lido, ";
                continue;
            }
            object22 = g.a((CertificateToken)object22, (SignatureValidationContext)commonCertificateSource, false);
            object = (String)object + (String)object22.get("result");
            if (((Boolean)object22.get("valid")).booleanValue()) continue;
            bl = false;
        }
        object = (((String)object).trim() + "&").replace(",&", "");
        a.info((String)object);
        if (bl) {
            return "";
        }
        return object;
    }

    private static Map<String, Object> a(CertificateToken certificateToken, SignatureValidationContext signatureValidationContext, boolean bl) {
        HashMap<String, Object> hashMap = new HashMap<String, Object>();
        if (signatureValidationContext.getProcessedRevocations().isEmpty()) {
            if (bl) {
                hashMap.put("result", "Certificado intermedio en TSL sin informaci\u00f3n de revocaci\u00f3n, ");
            } else {
                hashMap.put("result", "Sin informaci\u00f3n de revocaci\u00f3n, ");
            }
            hashMap.put("valid", Boolean.FALSE);
        } else if ((certificateToken = g.a(certificateToken, signatureValidationContext)) == null) {
            if (bl) {
                hashMap.put("result", "Certificado intermedio en TSL sin informaci\u00f3n de revocaci\u00f3n, ");
            } else {
                hashMap.put("result", "Sin informaci\u00f3n de revocaci\u00f3n, ");
            }
            hashMap.put("valid", Boolean.FALSE);
        } else if ((certificateToken = certificateToken.getStatus()) == null) {
            if (bl) {
                hashMap.put("result", "Certificado intermedio en TSL sin informaci\u00f3n de revocaci\u00f3n, ");
            } else {
                hashMap.put("result", "Sin informaci\u00f3n de revocaci\u00f3n, ");
            }
            hashMap.put("valid", Boolean.FALSE);
        } else if (!certificateToken.isKnown()) {
            if (bl) {
                hashMap.put("result", "Certificado intermedio en TSL Indeterminado, ");
            } else {
                hashMap.put("result", "Indeterminado, ");
            }
            hashMap.put("valid", Boolean.FALSE);
        } else if (certificateToken.isGood()) {
            if (bl) {
                hashMap.put("result", "Certificado intermedio en TSL v\u00e1lido, ");
            } else {
                hashMap.put("result", "V\u00e1lido, ");
            }
            hashMap.put("valid", Boolean.TRUE);
        } else if (certificateToken.isRevoked()) {
            if (bl) {
                hashMap.put("result", "Certificado intermedio en TSL Revocado, ");
            } else {
                hashMap.put("result", "Revocado, ");
            }
            hashMap.put("valid", Boolean.FALSE);
        } else {
            if (bl) {
                hashMap.put("result", "Certificado intermedio en TSL sin informaci\u00f3n de revocaci\u00f3n, ");
            } else {
                hashMap.put("result", "Sin informaci\u00f3n de revocaci\u00f3n, ");
            }
            hashMap.put("valid", Boolean.FALSE);
        }
        return hashMap;
    }

    private static boolean a(Token token, ListCertificateSource listCertificateSource) {
        return token instanceof CertificateToken && listCertificateSource.isTrusted((CertificateToken)token);
    }

    private static RevocationToken a(CertificateToken certificateToken, SignatureValidationContext object) {
        for (RevocationToken revocationToken : object.getProcessedRevocations()) {
            if (!Utils.areStringsEqual((String)certificateToken.getDSSIdAsString(), (String)revocationToken.getRelatedCertificateId())) continue;
            return revocationToken;
        }
        return null;
    }

    public static String a(String string, int n) {
        return WordWrap.from((CharSequence)string).maxWidth((Number)n).extraWordChars("0123456789:-/").wrap();
    }

    public static boolean a(X509Certificate object) {
        boolean[] blArray = ((X509Certificate)object).getKeyUsage();
        object = blArray;
        if (blArray == null) {
            return false;
        }
        if (object[2] != false || object[3] != false) {
            return false;
        }
        return (boolean)object[1];
    }

    public static boolean b(X509Certificate object) {
        boolean[] blArray = ((X509Certificate)object).getKeyUsage();
        object = blArray;
        if (blArray == null) {
            return false;
        }
        if (object[2] != false || object[3] != false) {
            return false;
        }
        return (boolean)object[0];
    }

    public static String a(X509Certificate x509Certificate, String string) {
        int n;
        String string2 = "";
        if (x509Certificate.getSubjectDN().getName().contains(string) && (n = x509Certificate.getSubjectDN().getName().indexOf(string) + string.length()) >= 0) {
            int n2 = x509Certificate.getSubjectDN().getName().indexOf(",", n);
            string2 = n2 >= 0 ? x509Certificate.getSubjectDN().getName().substring(n, n2) : x509Certificate.getSubjectDN().getName().substring(n);
        }
        return string2;
    }

    public static String b(X509Certificate x509Certificate, String string) {
        int n;
        String string2 = "";
        if (x509Certificate.getIssuerDN().getName().contains(string) && (n = x509Certificate.getIssuerDN().getName().indexOf(string) + string.length()) >= 0) {
            int n2 = x509Certificate.getIssuerDN().getName().indexOf(",", n);
            string2 = n2 >= 0 ? x509Certificate.getIssuerDN().getName().substring(n, n2) : x509Certificate.getIssuerDN().getName().substring(n);
        }
        return string2;
    }

    public static String a(String string, String string2) {
        if (string.contains(string2)) {
            int n = string.indexOf(string2) + string2.length();
            if (n >= 0) {
                int n2 = string.indexOf(",", n);
                string = n2 >= 0 ? string.substring(n, n2) : string.substring(n);
            }
        } else {
            return "";
        }
        return string;
    }

    public static Client a(Class<?> clazz, URL trustManagerArray) {
        Client client = null;
        try {
            if (trustManagerArray.getProtocol().equalsIgnoreCase("https")) {
                trustManagerArray = new X509TrustManager[]{new h()};
                SSLContext sSLContext = SSLContext.getInstance("TLSv1.3");
                sSLContext.init(null, trustManagerArray, new SecureRandom());
                client = ((ClientBuilder)ClientBuilder.newBuilder().connectTimeout(5000L, TimeUnit.MILLISECONDS).sslContext(sSLContext).register(clazz)).build();
            } else if (trustManagerArray.getProtocol().equalsIgnoreCase("http")) {
                client = (Client)ClientBuilder.newClient().register(clazz);
            }
        }
        catch (Exception exception) {
            a.error(exception.getMessage());
        }
        return client;
    }

    public static String a(File file) {
        if (file.length() == 0L) {
            return "No se puede firmar, documento sin contenido (vac\u00edo).";
        }
        if (!file.getName().toLowerCase().endsWith(".pdf")) {
            return "No se puede firmar, documento sin extensi\u00f3n PDF";
        }
        PDDocument pDDocument = null;
        try {
            pDDocument = PDDocument.load((File)file);
            file = pDDocument.getDocumentCatalog();
            if (file.getCOSObject().containsKey("Collection")) {
                throw new Exception("No se puede firmar, el documento es una recopilaci\u00f3n (portafolio).");
            }
            if (file.getNames() != null && file.getNames().getEmbeddedFiles() != null && file.getNames().getEmbeddedFiles().getNames() != null) {
                throw new Exception("No se puede firmar, el documento tiene archivos embebidos");
            }
            if (g.a(pDDocument) > 0) {
                throw new Exception("No se puede firmar, el documento se firm\u00f3 con opci\u00f3n de \u00fanico firmante.");
            }
            pDDocument.close();
        }
        catch (Exception exception) {
            if (pDDocument != null) {
                try {
                    pDDocument.close();
                }
                catch (Exception exception2) {
                    a.error(exception2.getMessage());
                }
            }
            if (exception instanceof InvalidPasswordException) {
                return "No se puede firmar, el documento est\u00e1 protegido con contrase\u00f1a.";
            }
            return exception.getMessage();
        }
        return null;
    }

    public static int a(PDDocument pDDocument) {
        if ((pDDocument = pDDocument.getDocumentCatalog().getCOSObject().getDictionaryObject(COSName.PERMS)) instanceof COSDictionary && (pDDocument = ((COSDictionary)pDDocument).getDictionaryObject(COSName.DOCMDP)) instanceof COSDictionary && (pDDocument = ((COSDictionary)pDDocument).getDictionaryObject(COSName.REFERENCE)) instanceof COSArray) {
            COSArray cOSArray = (COSArray)pDDocument;
            for (int i = 0; i < cOSArray.size(); ++i) {
                pDDocument = cOSArray.getObject(i);
                if (!(pDDocument instanceof COSDictionary) || !COSName.DOCMDP.equals((Object)(pDDocument = (COSDictionary)pDDocument).getDictionaryObject(COSName.TRANSFORM_METHOD)) || !((pDDocument = pDDocument.getDictionaryObject(COSName.TRANSFORM_PARAMS)) instanceof COSDictionary)) continue;
                int n = ((COSDictionary)pDDocument).getInt(COSName.P, 2);
                if (n <= 0 || n > 3) {
                    n = 2;
                }
                return n;
            }
        }
        return 0;
    }

    public static String a(X509Certificate object) {
        String string = g.a((X509Certificate)object, "CN=");
        object = ((X509Certificate)object).getSerialNumber().toString(16).toUpperCase().toLowerCase();
        return string + " " + (String)object;
    }

    public static String a() {
        String string = "Plataforma Nacional de Firma Digital - Firma Per\u00fa 1.1.0";
        String string2 = g.b();
        String string3 = g.c();
        Object object = g.a(true, false);
        if (object == null) {
            object = g.a(false, true);
        }
        String string4 = object == null ? "NONE" : ((InetAddress)object).getHostAddress();
        String string5 = g.d();
        object = System.getProperty("user.name");
        if (object == null) {
            object = "NONE";
        }
        return string + " | DSS 5.11.1 | " + string2 + " | " + string3 + " | " + string4 + " | " + string5 + " | " + (String)object;
    }

    public static String b() {
        String string = System.getProperty("os.name").toLowerCase();
        if (string == null) {
            return "NONE";
        }
        if (string.contains("windows")) {
            return "Windows";
        }
        if (string.contains("linux")) {
            return "Linux";
        }
        if (string.contains("mac") || string.contains("os\u00a0x")) {
            return "macOS";
        }
        return "NONE";
    }

    private static String c() {
        block6: {
            try {
                Object object = g.a(true, false);
                if (object == null) {
                    object = g.a(false, true);
                }
                if (object != null) {
                    Enumeration<InetAddress> enumeration = ((NetworkInterface)object).getInetAddresses();
                    while (enumeration.hasMoreElements()) {
                        byte[] byArray;
                        if (enumeration.nextElement().isLoopbackAddress() || (byArray = ((NetworkInterface)object).getHardwareAddress()) == null) continue;
                        object = new StringBuilder();
                        for (int i = 0; i < byArray.length; ++i) {
                            ((StringBuilder)object).append(String.format("%02X%s", byArray[i], ""));
                        }
                        return ((StringBuilder)object).toString().toUpperCase();
                    }
                    break block6;
                }
                return "NONE";
            }
            catch (SocketException socketException) {
                System.err.println(socketException.getMessage());
            }
        }
        return "NONE";
    }

    private static NetworkInterface a(boolean bl, boolean bl2) {
        try {
            Enumeration<NetworkInterface> enumeration = NetworkInterface.getNetworkInterfaces();
            while (enumeration.hasMoreElements()) {
                NetworkInterface networkInterface = enumeration.nextElement();
                Enumeration<InetAddress> enumeration2 = networkInterface.getInetAddresses();
                while (enumeration2.hasMoreElements()) {
                    InetAddress inetAddress = enumeration2.nextElement();
                    if (inetAddress.isLoopbackAddress() || !(inetAddress instanceof Inet4Address ? !bl2 : inetAddress instanceof Inet6Address && !bl)) continue;
                    return networkInterface;
                }
            }
        }
        catch (SocketException socketException) {
            System.err.println(socketException.getMessage());
        }
        return null;
    }

    private static InetAddress a(boolean bl, boolean bl2) {
        try {
            Enumeration<NetworkInterface> enumeration = NetworkInterface.getNetworkInterfaces();
            while (enumeration.hasMoreElements()) {
                Enumeration<InetAddress> enumeration2 = enumeration.nextElement().getInetAddresses();
                while (enumeration2.hasMoreElements()) {
                    InetAddress inetAddress = enumeration2.nextElement();
                    if (inetAddress.isLoopbackAddress() || !(inetAddress instanceof Inet4Address ? !bl2 : inetAddress instanceof Inet6Address && !bl)) continue;
                    return inetAddress;
                }
            }
        }
        catch (SocketException socketException) {
            System.err.println(socketException.getMessage());
        }
        return null;
    }

    private static String d() {
        try {
            return InetAddress.getLocalHost().getHostName();
        }
        catch (UnknownHostException unknownHostException) {
            System.err.println(unknownHostException.getMessage());
            return "NONE";
        }
    }

    public static Image a(String object) {
        object = g.class.getResource("/images/".concat(String.valueOf(object)));
        return new ImageIcon((URL)object).getImage();
    }

    public static byte[] a(byte[] byArray, String object) {
        byte[] byArray2 = null;
        byte[] byArray3 = new byte[]{48, 49, 48, 13, 6, 9, 96, -122, 72, 1, 101, 3, 4, 2, 1, 5, 0, 4, 32};
        byte[] byArray4 = new byte[]{48, 65, 48, 13, 6, 9, 96, -122, 72, 1, 101, 3, 4, 2, 2, 5, 0, 4, 48};
        byte[] byArray5 = new byte[]{48, 81, 48, 13, 6, 9, 96, -122, 72, 1, 101, 3, 4, 2, 3, 5, 0, 4, 64};
        int n = -1;
        switch (((String)object).hashCode()) {
            case -1523887726: {
                if (!((String)object).equals("SHA-256")) break;
                n = 0;
                break;
            }
            case -1850268089: {
                if (!((String)object).equals("SHA256")) break;
                n = 1;
                break;
            }
            case -1523886674: {
                if (!((String)object).equals("SHA-384")) break;
                n = 2;
                break;
            }
            case -1850267037: {
                if (!((String)object).equals("SHA384")) break;
                n = 3;
                break;
            }
            case -1523884971: {
                if (!((String)object).equals("SHA-512")) break;
                n = 4;
                break;
            }
            case -1850265334: {
                if (!((String)object).equals("SHA512")) break;
                n = 5;
            }
        }
        switch (n) {
            case 0: 
            case 1: {
                byArray2 = byArray3;
                break;
            }
            case 2: 
            case 3: {
                byArray2 = byArray4;
                break;
            }
            case 4: 
            case 5: {
                byArray2 = byArray5;
            }
        }
        object = new ByteArrayOutputStream();
        if (byArray2 != null) {
            ((OutputStream)object).write(byArray2);
        }
        ((OutputStream)object).write(byArray);
        return ((ByteArrayOutputStream)object).toByteArray();
    }

    public static String b(String stringArray, String string) {
        String string2 = "ok";
        a.info("Realizando validaci\u00f3n de la versi\u00f3n.");
        boolean bl = false;
        String[] stringArray2 = stringArray = stringArray.split("&");
        int n = stringArray.length;
        for (int i = 0; i < n; ++i) {
            if (!stringArray2[i].equals(string)) continue;
            bl = true;
            break;
        }
        if (!bl) {
            string2 = "Versi\u00f3n incorrecta, actualice a la versi\u00f3n " + stringArray[stringArray.length - 1];
        } else {
            a.info("Versi\u00f3n de la aplicaci\u00f3n vigente.");
        }
        return string2;
    }

    public static File[] a(String object, String string) {
        object = new File((String)object);
        string = new i(string);
        return ((File)object).listFiles((FilenameFilter)((Object)string));
    }

    public static boolean a() {
        boolean bl = true;
        try {
            Object object;
            Object object2;
            Object object3 = new File(o.d);
            if (!((File)object3).exists()) {
                ((File)object3).mkdirs();
            }
            if (!((File)(object2 = new File(((File)object3).getPath(), "stamp3_1.png"))).exists()) {
                object = g.class.getResourceAsStream("/stamps/stamp3_1.png");
                Files.copy((InputStream)object, ((File)object2).toPath(), StandardCopyOption.REPLACE_EXISTING);
                ((InputStream)object).close();
            }
            if (!((File)(object = new File(((File)object3).getPath(), "stamp3_2.png"))).exists()) {
                object2 = g.class.getResourceAsStream("/stamps/stamp3_2.png");
                Files.copy((InputStream)object2, ((File)object).toPath(), StandardCopyOption.REPLACE_EXISTING);
                ((InputStream)object2).close();
            }
            if (!((File)(object2 = new File(((File)object3).getPath(), "stamp3_3.png"))).exists()) {
                object = g.class.getResourceAsStream("/stamps/stamp3_3.png");
                Files.copy((InputStream)object, ((File)object2).toPath(), StandardCopyOption.REPLACE_EXISTING);
                ((InputStream)object).close();
            }
            if (!((File)(object = new File(((File)object3).getPath(), "stamp3_4.png"))).exists()) {
                object3 = g.class.getResourceAsStream("/stamps/stamp3_4.png");
                Files.copy((InputStream)object3, ((File)object).toPath(), StandardCopyOption.REPLACE_EXISTING);
                ((InputStream)object3).close();
            }
        }
        catch (Exception exception) {
            a.error(exception.getMessage());
            bl = false;
        }
        return bl;
    }

    public static String a(String string) {
        return o.d + File.separator + string;
    }

    public static SignaturePackaging a(String string, String string2) {
        SignaturePackaging signaturePackaging = null;
        if (string2 == null) {
            string2 = "";
        }
        int n = -1;
        switch (string.hashCode()) {
            case 75916417: {
                if (!string.equals("PAdES")) break;
                n = 0;
                break;
            }
            case 83304585: {
                if (!string.equals("XAdES")) break;
                n = 1;
                break;
            }
            case 63910644: {
                if (!string.equals("CAdES")) break;
                n = 2;
            }
        }
        block5 : switch (n) {
            case 0: {
                signaturePackaging = SignaturePackaging.ENVELOPED;
                break;
            }
            case 1: {
                switch (string2) {
                    case "enveloped": {
                        signaturePackaging = SignaturePackaging.ENVELOPED;
                        break block5;
                    }
                    case "enveloping": {
                        signaturePackaging = SignaturePackaging.ENVELOPING;
                        break block5;
                    }
                    case "detached": {
                        signaturePackaging = SignaturePackaging.DETACHED;
                        break block5;
                    }
                    case "internallydetached": {
                        signaturePackaging = SignaturePackaging.INTERNALLY_DETACHED;
                        break block5;
                    }
                }
                signaturePackaging = SignaturePackaging.ENVELOPED;
                break;
            }
            case 2: {
                switch (string2) {
                    case "enveloping": {
                        signaturePackaging = SignaturePackaging.ENVELOPING;
                        break block5;
                    }
                    case "detached": {
                        signaturePackaging = SignaturePackaging.DETACHED;
                        break block5;
                    }
                }
                signaturePackaging = SignaturePackaging.DETACHED;
            }
        }
        return signaturePackaging;
    }

    public static String a(String string, String string2, String string3, String string4) {
        String string5;
        File file = null;
        if (string2 == null) {
            string2 = "";
        }
        if ((string5 = FilenameUtils.getExtension((String)string4)) == null || string5.equals("")) {
            string5 = "tmp";
        }
        int n = -1;
        switch (string.hashCode()) {
            case 75916417: {
                if (!string.equals("PAdES")) break;
                n = 0;
                break;
            }
            case 83304585: {
                if (!string.equals("XAdES")) break;
                n = 1;
                break;
            }
            case 63910644: {
                if (!string.equals("CAdES")) break;
                n = 2;
            }
        }
        block5 : switch (n) {
            case 0: {
                file = new File(string3, string4.replace(".".concat(String.valueOf(string5)), "[FP].pdf"));
                break;
            }
            case 1: {
                switch (string2) {
                    case "enveloped": {
                        file = new File(string3, string4.replace(".".concat(String.valueOf(string5)), "[FP].xml"));
                        break block5;
                    }
                    case "enveloping": {
                        file = new File(string3, string4.replace(".".concat(String.valueOf(string5)), "-" + string5 + "-enveloping[FP].xml"));
                        break block5;
                    }
                    case "detached": {
                        file = new File(string3, string4.replace(".".concat(String.valueOf(string5)), "-" + string5 + "-detached[FP].xml"));
                        break block5;
                    }
                    case "internallydetached": {
                        file = new File(string3, string4.replace(".".concat(String.valueOf(string5)), "-" + string5 + "-internallydetached[FP].xml"));
                        break block5;
                    }
                }
                file = new File(string3, string4.replace(".".concat(String.valueOf(string5)), "[FP].xml"));
                break;
            }
            case 2: {
                switch (string2) {
                    case "enveloping": {
                        file = new File(string3, string4.replace(".".concat(String.valueOf(string5)), "-" + string5 + "-enveloping[FP].p7s"));
                        break block5;
                    }
                    case "detached": {
                        file = new File(string3, string4.replace(".".concat(String.valueOf(string5)), "-" + string5 + "-detached[FP].p7s"));
                        break block5;
                    }
                }
                file = new File(string3, string4.replace(".".concat(String.valueOf(string5)), "-" + string5 + "-detached[FP].p7s"));
            }
        }
        return file.getPath();
    }

    public static String b(String string) {
        if ((string = FilenameUtils.getExtension((String)string)) == null || string.equals("")) {
            string = "tmp";
        }
        return string.toLowerCase();
    }

    public static d a(PDDocument pDDocument, int n, String string, int n2, String string2, String string3, int n3, String string4) {
        SignatureImageTextParameters signatureImageTextParameters = new SignatureImageTextParameters();
        DSSFileFont dSSFileFont = new DSSFileFont(g.class.getResourceAsStream("/fonts/OpenSansRegular.ttf"));
        dSSFileFont.setSize((float)n);
        signatureImageTextParameters.setFont((DSSFont)dSSFileFont);
        signatureImageTextParameters.setBackgroundColor(new Color(255, 255, 255, 0));
        signatureImageTextParameters.setTextColor(new Color(0, 0, 0));
        Object object = "Firmado digitalmente por:\n" + g.a(string, n2 - 4);
        string = "Motivo: ".concat(String.valueOf(string2));
        string2 = "Fecha: " + g.a(new Date());
        object = (String)object + "\n" + string + "\n" + string2;
        if (string3 != null && !string3.trim().equals("")) {
            object = (String)object + "\nCargo: " + string3;
        }
        object = g.a((String)object, n2);
        signatureImageTextParameters.setText((String)object);
        signatureImageTextParameters.setPadding(0.0f);
        string = new SignatureImageParameters();
        string.setBackgroundColor(new Color(255, 255, 255, 0));
        string.setDpi(Integer.valueOf(95));
        switch (n3) {
            case 1: {
                signatureImageTextParameters.setSignerTextPosition(SignerTextPosition.RIGHT);
                string.setTextParameters(signatureImageTextParameters);
                string.setImage((DSSDocument)new FileDocument(string4));
                break;
            }
            case 2: {
                signatureImageTextParameters.setSignerTextPosition(SignerTextPosition.BOTTOM);
                signatureImageTextParameters.setSignerTextHorizontalAlignment(SignerTextHorizontalAlignment.LEFT);
                string.setTextParameters(signatureImageTextParameters);
                string.setTextParameters(signatureImageTextParameters);
                string.setImage((DSSDocument)new FileDocument(string4));
                break;
            }
            case 3: {
                string.setImage((DSSDocument)new FileDocument(string4));
                signatureImageTextParameters.setText(" ");
                signatureImageTextParameters.setSignerTextPosition(SignerTextPosition.LEFT);
                string.setTextParameters(signatureImageTextParameters);
                break;
            }
            case 4: {
                string.setTextParameters(signatureImageTextParameters);
                break;
            }
            default: {
                signatureImageTextParameters.setSignerTextPosition(SignerTextPosition.RIGHT);
                string.setTextParameters(signatureImageTextParameters);
                string.setImage((DSSDocument)new FileDocument(string4));
            }
        }
        try {
            object = new d();
            object.init((SignatureImageParameters)string, pDDocument, new SignatureOptions());
            ((d)((Object)object)).draw();
        }
        catch (IOException iOException) {
            object = null;
            a.error("Error al generar la imagen del estampado");
        }
        return object;
    }

    /*
     * Enabled aggressive block sorting
     * Enabled unnecessary exception pruning
     * Enabled aggressive exception aggregation
     */
    public static DSSDocument a(File file, int n) {
        PDDocument pDDocument = null;
        try {
            FileDocument fileDocument;
            block48: {
                Throwable throwable;
                Object object;
                Object object22;
                block49: {
                    if (n == 0) return new FileDocument(file);
                    if (n >= 3) {
                        return new FileDocument(file);
                    }
                    pDDocument = PDDocument.load((File)file);
                    if (pDDocument.getSignatureDictionaries().isEmpty()) break block49;
                    fileDocument = new FileDocument(file);
                    break block48;
                }
                for (Object object22 : pDDocument.getPages()) {
                    object = new PDPageContentStream(pDDocument, (PDPage)object22, PDPageContentStream.AppendMode.APPEND, false, true);
                    throwable = null;
                    try {
                        block51: {
                            float f;
                            float f2;
                            block50: {
                                f2 = object22.getMediaBox().getHeight();
                                f = object22.getMediaBox().getWidth();
                                object.setFont((PDFont)PDType1Font.COURIER, 7.0f);
                                object.beginText();
                                if (n != 1) break block50;
                                switch (object22.getRotation()) {
                                    case 0: {
                                        object.setTextMatrix(Matrix.getRotateInstance((double)Math.toRadians(90.0), (float)12.0f, (float)(f2 *= 0.1f)));
                                        break;
                                    }
                                    case 90: {
                                        float f3 = f;
                                        f = f3 - f3 * 0.1f;
                                        object.setTextMatrix(Matrix.getRotateInstance((double)Math.toRadians(180.0), (float)f, (float)12.0f));
                                        break;
                                    }
                                    case 180: {
                                        float f4 = f2;
                                        f2 = f4 - f4 * 0.1f;
                                        object.setTextMatrix(Matrix.getRotateInstance((double)Math.toRadians(270.0), (float)(f - 12.0f), (float)f2));
                                        break;
                                    }
                                    case 270: {
                                        object.setTextMatrix(Matrix.getRotateInstance((double)Math.toRadians(0.0), (float)(f *= 0.1f), (float)(f2 - 12.0f)));
                                        break;
                                    }
                                    default: {
                                        object.setTextMatrix(Matrix.getRotateInstance((double)Math.toRadians(90.0), (float)12.0f, (float)f2));
                                        break;
                                    }
                                }
                                break block51;
                            }
                            switch (object22.getRotation()) {
                                case 0: {
                                    f2 *= 0.1f;
                                    break;
                                }
                                case 90: {
                                    float f5 = f;
                                    f = f5 - f5 * 0.1f;
                                    object.setTextMatrix(Matrix.getRotateInstance((double)Math.toRadians(180.0), (float)f, (float)(f2 - 12.0f)));
                                    break block51;
                                }
                                case 180: {
                                    float f6 = f2;
                                    f2 = f6 - f6 * 0.1f;
                                    object.setTextMatrix(Matrix.getRotateInstance((double)Math.toRadians(270.0), (float)12.0f, (float)f2));
                                    break block51;
                                }
                                case 270: {
                                    object.setTextMatrix(Matrix.getRotateInstance((double)Math.toRadians(0.0), (float)(f *= 0.1f), (float)12.0f));
                                    break block51;
                                }
                            }
                            object.setTextMatrix(Matrix.getRotateInstance((double)Math.toRadians(90.0), (float)(f - 12.0f), (float)f2));
                        }
                        object.setNonStrokingColor(Color.GRAY);
                        object.showText("Documento electr\u00f3nico firmado digitalmente en el marco de la Ley N\u00b027269, Ley de Firmas y Certificados Digitales, su reglamento y modificatorias.");
                        object.newLineAtOffset(0.0f, -7.0f);
                        object.showText("La integridad del documento y la autor\u00eda de la(s) firma(s) pueden ser verificadas en: ");
                        object.setNonStrokingColor(Color.BLUE);
                        object.showText("https://apps.firmaperu.gob.pe/web/validador.xhtml");
                        object.endText();
                    }
                    catch (Throwable throwable2) {
                        Throwable throwable3 = throwable2;
                        throwable = throwable2;
                        throw throwable3;
                    }
                    finally {
                        if (throwable != null) {
                            try {
                                object.close();
                            }
                            catch (Throwable throwable4) {
                                throwable.addSuppressed(throwable4);
                            }
                            continue;
                        }
                        object.close();
                    }
                }
                ByteArrayOutputStream byteArrayOutputStream = new ByteArrayOutputStream();
                object22 = null;
                try {
                    pDDocument.save((OutputStream)byteArrayOutputStream);
                    object = new ByteArrayInputStream(byteArrayOutputStream.toByteArray());
                    throwable = null;
                    try {
                        fileDocument = new InMemoryDocument((InputStream)object);
                    }
                    catch (Throwable throwable5) {
                        Throwable throwable6 = throwable5;
                        throwable = throwable5;
                        throw throwable6;
                    }
                    finally {
                        if (throwable != null) {
                            try {
                                ((InputStream)object).close();
                            }
                            catch (Throwable throwable7) {
                                throwable.addSuppressed(throwable7);
                            }
                        } else {
                            ((InputStream)object).close();
                        }
                    }
                }
                catch (Throwable throwable8) {
                    object = throwable8;
                    object22 = throwable8;
                    throw object;
                }
                finally {
                    if (object22 != null) {
                        try {
                            byteArrayOutputStream.close();
                        }
                        catch (Throwable throwable9) {
                            ((Throwable)object22).addSuppressed(throwable9);
                        }
                    } else {
                        byteArrayOutputStream.close();
                    }
                }
            }
            pDDocument.close();
            return fileDocument;
        }
        catch (Exception exception) {
            a.error(exception.getMessage());
            if (pDDocument == null) throw new Exception("No se pudo agregar la glosa al documento " + file.getName());
            pDDocument.close();
            throw new Exception("No se pudo agregar la glosa al documento " + file.getName());
        }
    }

    public static void a() {
        File[] fileArray = new File(o.a);
        try {
            File[] fileArray2 = fileArray.listFiles();
            if (fileArray2.length > 0) {
                a.info("Limpiando CRLs existentes en el directorio " + fileArray.getPath());
                fileArray = fileArray2;
                int n = fileArray2.length;
                for (int j = 0; j < n; ++j) {
                    File file = fileArray[j];
                    if (!file.isFile()) continue;
                    file.delete();
                }
                Thread.sleep(500L);
            }
            return;
        }
        catch (InterruptedException interruptedException) {
            a.error(interruptedException.getMessage());
            return;
        }
    }

    private static /* synthetic */ void a(List list, CertificateToken certificateToken) {
        list.add(certificateToken.getCertificate());
    }
}
